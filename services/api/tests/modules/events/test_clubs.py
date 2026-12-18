"""T-08.1 (#26): kulüpler ve temsilcilik (FR-47). Admin uçları #34'te; burada public arayüz ve
temsilcinin hangi kulüpleri yönetebileceğini gösteren liste test edilir (MT-US12-01)."""

import pymysql
import pytest
from events_testdata import CLUBS_API, MakeUser, error_code
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.events import service as event_service
from app.modules.events.models import ClubRepresentative
from app.modules.events.public import (
    add_club_representative,
    create_club,
    remove_club_representative,
)
from app.modules.users.public import User, create_user


def _manageable(client: TestClient) -> dict[int, bool]:
    response = client.get(CLUBS_API, params={"limit": 100})
    assert response.status_code == 200
    return {item["id"]: item["can_manage"] for item in response.json()["items"]}


def test_clubs_list_marks_the_clubs_the_caller_can_manage(
    as_rep_k: TestClient, as_admin: TestClient, as_student: TestClient, clubs: dict[str, int]
) -> None:
    rep = _manageable(as_rep_k)
    assert (rep[clubs["K"]], rep[clubs["L"]]) == (True, False)
    admin = _manageable(as_admin)
    assert (admin[clubs["K"]], admin[clubs["L"]]) == (True, True)
    student = _manageable(as_student)
    assert (student[clubs["K"]], student[clubs["L"]]) == (False, False)


def test_clubs_list_item_shape(as_student: TestClient, clubs: dict[str, int]) -> None:
    items = as_student.get(CLUBS_API, params={"limit": 100}).json()["items"]
    item = next(i for i in items if i["id"] == clubs["K"])
    assert item == {"id": clubs["K"], "name": "Test Kulübü K", "can_manage": False}


def test_clubs_list_requires_login(client: TestClient, db: Session) -> None:
    response = client.get(CLUBS_API)
    assert response.status_code == 401
    assert error_code(response) == "UNAUTHORIZED"


def test_club_names_are_unique(db: Session, clubs: dict[str, int]) -> None:
    with pytest.raises(ConflictError) as exc:
        create_club(db, name="Test Kulübü K")
    assert exc.value.code == "CLUB_NAME_TAKEN"


def test_representative_assignment_is_idempotent_and_revocable(
    db: Session, as_rep_k: TestClient, rep_k: User, clubs: dict[str, int]
) -> None:
    add_club_representative(db, clubs["K"], rep_k.id)  # ikinci kez: hata yok
    add_club_representative(db, clubs["L"], rep_k.id)
    db.commit()
    assert _manageable(as_rep_k)[clubs["L"]] is True

    remove_club_representative(db, clubs["L"], rep_k.id)
    remove_club_representative(db, clubs["L"], rep_k.id)  # ikinci kez: hata yok
    db.commit()
    assert _manageable(as_rep_k)[clubs["L"]] is False
    assert _manageable(as_rep_k)[clubs["K"]] is True


def test_assigning_to_unknown_club_or_user_fails(
    db: Session, rep_k: User, clubs: dict[str, int]
) -> None:
    with pytest.raises(NotFoundError) as club_exc:
        add_club_representative(db, 999999999, rep_k.id)
    assert club_exc.value.code == "CLUB_NOT_FOUND"
    with pytest.raises(NotFoundError) as user_exc:
        add_club_representative(db, clubs["K"], 999999999)
    assert user_exc.value.code == "USER_NOT_FOUND"


def test_concurrent_duplicate_club_name_is_a_409(
    db: Session, clubs: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ön kontrolü geçen eşzamanlı istek unique ihlaline (1062) çarpar: yine 409."""
    monkeypatch.setattr(event_service, "_club_name_in_use", lambda *_: False)
    with pytest.raises(ConflictError) as exc:
        create_club(db, name="Test Kulübü K")
    assert exc.value.code == "CLUB_NAME_TAKEN"
    # Oturum kullanılabilir kalır; diğer kulüp yine oluşturulabilir.
    assert create_club(db, name="Test Kulübü M").name == "Test Kulübü M"


def test_club_integrity_error_other_than_a_duplicate_is_not_a_409(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_flush(*_args, **_kwargs):
        raise IntegrityError("INSERT", {}, pymysql.err.IntegrityError(1452, "foreign key"))

    monkeypatch.setattr(db, "flush", broken_flush)
    with pytest.raises(IntegrityError):
        create_club(db, name="Yeni Kulüp")


def test_concurrent_duplicate_representative_is_ignored(
    db: Session, clubs: dict[str, int], rep_k: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Çift tıklama: ikinci ekleme 1062'ye takılır ve sessizce geçer (M-03).

    #317'den beri ön kontrol yok (eski görüntüde silinmiş satırı "var" sanıyordu); `rep_k` zaten
    temsilci olduğu için ekleme her zaman doğrudan 1062'ye gider.
    """
    add_club_representative(db, clubs["K"], rep_k.id)
    count = db.scalar(
        select(func.count())
        .select_from(ClubRepresentative)
        .where(ClubRepresentative.club_id == clubs["K"])
    )
    assert count == 1
    # Oturum kullanılabilir kalır.
    assert create_club(db, name="Test Kulübü M").name == "Test Kulübü M"


def test_representative_integrity_error_other_than_a_duplicate_is_raised(
    db: Session, clubs: dict[str, int], make_user: MakeUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = make_user()

    def broken_flush(*_args, **_kwargs):
        raise IntegrityError("INSERT", {}, pymysql.err.IntegrityError(1452, "foreign key"))

    monkeypatch.setattr(db, "flush", broken_flush)
    with pytest.raises(IntegrityError):
        add_club_representative(db, clubs["K"], user.id)


def test_unverified_account_cannot_become_a_representative(
    db: Session, clubs: dict[str, int]
) -> None:
    """#177'deki rol kuralıyla aynı: hesabı adresin sahibi açmamış olabilir (M-03)."""
    user = create_user(
        db, email="dogrulanmamis-temsilci@itu.edu.tr", full_name="X", password_hash="x"
    )
    db.flush()
    with pytest.raises(ConflictError) as exc:
        add_club_representative(db, clubs["K"], user.id)
    assert exc.value.code == "USER_NOT_VERIFIED"
    assert db.get(ClubRepresentative, (clubs["K"], user.id)) is None
