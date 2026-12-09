"""T-03 (communities) test fixture'ları.

- `courses`: güncel döneme üç ders yükler (iki aktif, bir pasif) ve `{kod: id}` döner.
- `make_user(roles=...)`: veritabanında e-postası doğrulanmış gerçek bir kullanıcı oluşturur
  (üyelik ve moderatör satırları `users.id`'ye bağlı).
- `client_for(user)`: test DB oturumuna bağlı, o kullanıcı olarak istek atan istemci.
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from collections.abc import Callable, Iterable
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.public import CurrentUser, get_current_user
from app.modules.courses.models import Course
from app.modules.courses.public import import_course_csv, set_current_term
from app.modules.users.public import (
    Role,
    User,
    create_user,
    mark_email_verified,
    set_user_roles,
)

TERM_CODE = "2026-2027-bahar"
HEADER = "course_code,course_name,crn,instructor"
FIRST_UPLOAD = (
    "BLG 101E,Bilgisayar Mühendisliğine Giriş,21345,Ayşe Yılmaz",
    "MAT 103E,Matematik I,22001,Zeynep Kaya",
    "FIZ 101E,Fizik I,23010,Ali Demir",
)

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]

_emails = itertools.count(1)


def _csv(rows: Iterable[str]) -> bytes:
    return ("\r\n".join([HEADER, *rows]) + "\r\n").encode()


@pytest.fixture
def courses(db: Session) -> dict[str, int]:
    """BLG 101E ve MAT 103E aktif; FIZ 101E ikinci yüklemede çıkarıldığı için pasif."""
    import_course_csv(db, term_code=TERM_CODE, term_name="2026–2027 Bahar", data=_csv(FIRST_UPLOAD))
    import_course_csv(
        db, term_code=TERM_CODE, term_name="2026–2027 Bahar", data=_csv(FIRST_UPLOAD[:2])
    )
    set_current_term(db, TERM_CODE)
    return {c.code: c.id for c in db.scalars(select(Course))}


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db,
            email=f"kullanici{next(_emails)}@itu.edu.tr",
            full_name=name,
            password_hash="x",
        )
        mark_email_verified(db, user, at=datetime.now(UTC))
        if roles:
            set_user_roles(db, user.id, roles)
        db.commit()
        db.refresh(user)
        return user

    return _make


@pytest.fixture
def client_for(db: Session) -> ClientFor:
    def _client(user: User) -> TestClient:
        app = create_app()
        app.dependency_overrides[get_db] = lambda: db
        current = CurrentUser(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            roles=user.role_set,
            session_id=1,
        )
        app.dependency_overrides[get_current_user] = lambda: current
        return TestClient(app)

    return _client


@pytest.fixture
def student(make_user: MakeUser) -> User:
    return make_user(name="Mert Öğrenci")


@pytest.fixture
def as_student(client_for: ClientFor, student: User) -> TestClient:
    return client_for(student)


@pytest.fixture
def admin(make_user: MakeUser) -> User:
    return make_user(Role.ADMIN, name="Deniz Yönetici")


@pytest.fixture
def as_admin(client_for: ClientFor, admin: User) -> TestClient:
    return client_for(admin)


@pytest.fixture
def moderator(make_user: MakeUser) -> User:
    """`community_moderator` rolü olan ama henüz hiçbir topluluğa atanmamış kullanıcı."""
    return make_user(Role.STUDENT, Role.COMMUNITY_MODERATOR, name="Zeynep Moderatör")


@pytest.fixture
def as_moderator(client_for: ClientFor, moderator: User) -> TestClient:
    return client_for(moderator)
