"""#31 PR B (profil, FR-38, FR-48) test fixture'ları.

- `make_user(*roles)`, `client_for(user)`: paylaşılan test uygulamasında (#285) o kullanıcı
  olarak istek atan istemci (kalıp: listings).
- `clock`: ilan servisinin saatini `T0`'a dondurur; rozet saati `BADGE_NOW`'dadır.
- `owner` profilin sahibi, `visitor` başka bir öğrenci. `place`: testlere ait kampüs lokasyonu.
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from profile_testdata import BADGE_NOW, ClientFor, Clock, MakeUser
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.badges import clock as badge_clock
from app.modules.listings import service as listings_service
from app.modules.locations.public import LocationOut, create_location
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

_emails = itertools.count(1)
_codes = itertools.count(1)


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"profil{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
        )
        mark_email_verified(db, user, at=datetime.now(UTC))
        set_user_roles(db, user.id, roles or (Role.STUDENT,))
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
    monkeypatch.setattr(listings_service, "_now", lambda: clock.now)
    monkeypatch.setattr(badge_clock, "utcnow", lambda: BADGE_NOW)
    return clock


@pytest.fixture
def place(db: Session) -> LocationOut:
    number = next(_codes)
    location = create_location(
        db,
        code=f"test-profil-{number}",
        name=f"Profil Noktası {number}",
        category="library",
        latitude=41.103665,
        longitude=29.021151,
        checkin_radius_m=60,
    )
    db.commit()
    return location


@pytest.fixture
def owner(make_user: MakeUser) -> User:
    return make_user(name="Ayşe Sahip")


@pytest.fixture
def visitor(make_user: MakeUser) -> User:
    return make_user(name="Mert Ziyaretçi")


@pytest.fixture
def as_owner(client_for: ClientFor, owner: User) -> TestClient:
    return client_for(owner)


@pytest.fixture
def as_visitor(client_for: ClientFor, visitor: User) -> TestClient:
    return client_for(visitor)
