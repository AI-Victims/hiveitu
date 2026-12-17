"""T-04.1 (#17) test fixture'ları.

- `courses`: katalog; BLG 101E ve MAT 103E aktif, FIZ 101E pasif.
- `make_user(*roles)`, `client_for(user)`: test DB oturumuna bağlı istemci (kalıp: study_groups).
- `set_threshold(n)`: `PETITION_SIGNATURE_THRESHOLD` ayarı (#153). Her test eşiksiz başlar;
  yerel `.env` sonucu etkilemez.
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from petitions_testdata import ClientFor, MakeUser, SetThreshold
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.courses.models import Course
from app.modules.courses.public import import_course_csv, set_current_term
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

TERM_CODE = "2026-2027-bahar"
HEADER = "course_code,course_name,crn,instructor"
UPLOAD = (
    "BLG 101E,Bilgisayar Mühendisliğine Giriş,21345,Ayşe Yılmaz",
    "MAT 103E,Matematik I,22001,Zeynep Kaya",
    "FIZ 101E,Fizik I,23010,Ali Demir",
)

_emails = itertools.count(1)


def _csv(rows: Iterable[str]) -> bytes:
    return ("\r\n".join([HEADER, *rows]) + "\r\n").encode()


@pytest.fixture(autouse=True)
def set_threshold(monkeypatch: pytest.MonkeyPatch) -> Iterator[SetThreshold]:
    def _set(value: int | None) -> None:
        monkeypatch.setenv("PETITION_SIGNATURE_THRESHOLD", "" if value is None else str(value))
        get_settings.cache_clear()

    _set(None)
    yield _set
    get_settings.cache_clear()


@pytest.fixture
def courses(db: Session) -> dict[str, int]:
    """BLG 101E ve MAT 103E aktif; FIZ 101E ikinci yüklemede çıkarıldığı için pasif."""
    import_course_csv(db, term_code=TERM_CODE, term_name="2026–2027 Bahar", data=_csv(UPLOAD))
    import_course_csv(db, term_code=TERM_CODE, term_name="2026–2027 Bahar", data=_csv(UPLOAD[:2]))
    set_current_term(db, TERM_CODE)
    db.commit()
    return {c.code: c.id for c in db.scalars(select(Course))}


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"dilekce{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
        )
        mark_email_verified(db, user, at=datetime.now(UTC))
        if roles:
            set_user_roles(db, user.id, roles)
        db.commit()
        db.refresh(user)
        return user

    return _make


@pytest.fixture
def client_for(
    test_app: FastAPI,
    make_actor_client: Callable[[CurrentUser | None], TestClient],
    db: Session,
) -> ClientFor:
    test_app.dependency_overrides[get_db] = lambda: db

    def _client(user: User) -> TestClient:
        current = CurrentUser(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            roles=user.role_set,
            session_id=1,
        )
        return make_actor_client(current)

    return _client


@pytest.fixture
def creator(make_user: MakeUser) -> User:
    return make_user(name="Ayşe Açan")


@pytest.fixture
def as_creator(client_for: ClientFor, creator: User) -> TestClient:
    return client_for(creator)


@pytest.fixture
def signers(make_user: MakeUser, client_for: ClientFor) -> list[tuple[User, TestClient]]:
    """Dört imzacı öğrenci ve istemcileri."""
    users = [make_user(name=f"İmzacı {i}") for i in range(1, 5)]
    return [(user, client_for(user)) for user in users]
