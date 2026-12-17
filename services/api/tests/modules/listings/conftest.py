"""T-07.1 (listings) test fixture'ları.

- `client_for(user)`: test DB oturumuna bağlı, o kullanıcı olarak istek atan istemci.
- `clock`: servisin saatini `T0`'a dondurur; testler ilerletir.
- `author` ilanı açar; `joiner` ve `other` katılır. `club_only` öğrenci rolü olmayan kullanıcıdır.
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from listings_testdata import ClientFor, Clock, MakeUser
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.listings import service
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

_emails = itertools.count(1)


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"ilan{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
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


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(service, "_now", lambda: clock.now)
    return clock


@pytest.fixture
def author(make_user: MakeUser) -> User:
    return make_user(name="Ayşe Açan")


@pytest.fixture
def joiner(make_user: MakeUser) -> User:
    return make_user(name="Mert Katılan")


@pytest.fixture
def other(make_user: MakeUser) -> User:
    return make_user(name="Ece Diğer")


@pytest.fixture
def club_only(make_user: MakeUser) -> User:
    return make_user(Role.CLUB_REPRESENTATIVE, name="Kulüp Temsilcisi")


@pytest.fixture
def as_author(client_for: ClientFor, author: User) -> TestClient:
    return client_for(author)


@pytest.fixture
def as_joiner(client_for: ClientFor, joiner: User) -> TestClient:
    return client_for(joiner)


@pytest.fixture
def as_other(client_for: ClientFor, other: User) -> TestClient:
    return client_for(other)


@pytest.fixture
def as_club_only(client_for: ClientFor, club_only: User) -> TestClient:
    return client_for(club_only)
