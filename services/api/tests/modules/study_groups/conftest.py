"""T-05.1 (study_groups) test fixture'ları.

- `community_id`: ders satırı olmayan bir topluluk (FR-17 yolu); `owner`, `member` ve
  `classmate` üyesidir, `outsider` değildir.
- `client_for(user)`: test DB oturumuna bağlı, o kullanıcı olarak istek atan istemci.
- `clock`: servisin saatini elle ilerletir.
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from study_groups_testdata import ClientFor, Clock, MakeUser

from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.communities.public import ensure_community_for_course
from app.modules.study_groups import service
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

_emails = itertools.count(1)


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"grup{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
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
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(service, "_now", lambda: clock.now)
    return clock


@pytest.fixture
def owner(make_user: MakeUser) -> User:
    return make_user(name="Ayşe Sahip")


@pytest.fixture
def member(make_user: MakeUser) -> User:
    return make_user(name="Mert Üye")


@pytest.fixture
def classmate(make_user: MakeUser) -> User:
    return make_user(name="Ece Sınıf")


@pytest.fixture
def outsider(make_user: MakeUser) -> User:
    return make_user(name="Can Dışarıda")


@pytest.fixture
def community_id(db: Session, owner: User, member: User, classmate: User) -> int:
    ref = ensure_community_for_course(
        db, code="BLG 202E", name="Veri Yapıları", member_ids=[owner.id, member.id, classmate.id]
    )
    db.commit()
    return ref.id


@pytest.fixture
def other_community_id(db: Session, owner: User, member: User) -> int:
    ref = ensure_community_for_course(
        db, code="MAT 201E", name="Lineer Cebir", member_ids=[owner.id, member.id]
    )
    db.commit()
    return ref.id


@pytest.fixture
def as_owner(client_for: ClientFor, owner: User) -> TestClient:
    return client_for(owner)


@pytest.fixture
def as_member(client_for: ClientFor, member: User) -> TestClient:
    return client_for(member)


@pytest.fixture
def as_classmate(client_for: ClientFor, classmate: User) -> TestClient:
    return client_for(classmate)


@pytest.fixture
def as_outsider(client_for: ClientFor, outsider: User) -> TestClient:
    return client_for(outsider)
