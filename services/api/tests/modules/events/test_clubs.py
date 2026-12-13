"""T-08.1 (#26): kulüpler ve temsilcilik (FR-47). Admin uçları #34'te; burada public arayüz ve
temsilcinin hangi kulüpleri yönetebileceğini gösteren liste test edilir (MT-US12-01)."""

import pytest
from events_testdata import CLUBS_API, error_code
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.events.public import (
    add_club_representative,
    create_club,
    remove_club_representative,
)
from app.modules.users.public import User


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
