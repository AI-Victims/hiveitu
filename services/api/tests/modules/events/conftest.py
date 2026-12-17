"""T-08.1 (#26) test fixture'ları.

- `make_user(*roles)`, `client_for(user)`: test DB oturumuna bağlı istemci (kalıp: petitions).
- Sunucu saati `NOW`'a dondurulur (`events/clock.py`); tüm testler aynı "şimdi"yi görür.
- `places`: testlere ait iki kampüs lokasyonu (seed'den bağımsız).
- `clubs`: K ve L kulüpleri; `rep_k` K'nin temsilcisi, `admin` yönetici, `student` öğrenci.
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from events_testdata import NOW, ClientFor, MakeUser
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.events import clock
from app.modules.events.public import add_club_representative, create_club
from app.modules.locations.public import create_location
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

_emails = itertools.count(1)


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> datetime:
    monkeypatch.setattr(clock, "utcnow", lambda: NOW)
    return NOW


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"etkinlik{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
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
def places(db: Session) -> dict[str, int]:
    """İki test lokasyonu: `kutuphane` ve `stadyum`."""
    first = create_location(
        db,
        code="test-kutuphane",
        name="Test Kütüphanesi",
        category="library",
        latitude=41.103665,
        longitude=29.021151,
        checkin_radius_m=60,
    )
    second = create_location(
        db,
        code="test-stadyum",
        name="Test Stadyumu",
        category="sports",
        latitude=41.101483,
        longitude=29.023341,
        checkin_radius_m=120,
    )
    db.commit()
    return {"kutuphane": first.id, "stadyum": second.id}


@pytest.fixture
def clubs(db: Session) -> dict[str, int]:
    k = create_club(db, name="Test Kulübü K")
    l_club = create_club(db, name="Test Kulübü L")
    db.commit()
    return {"K": k.id, "L": l_club.id}


@pytest.fixture
def rep_k(db: Session, make_user: MakeUser, clubs: dict[str, int]) -> User:
    user = make_user(Role.STUDENT, Role.CLUB_REPRESENTATIVE, name="K Temsilcisi")
    add_club_representative(db, clubs["K"], user.id)
    db.commit()
    return user


@pytest.fixture
def admin(make_user: MakeUser) -> User:
    return make_user(Role.ADMIN, name="Yönetici")


@pytest.fixture
def student(make_user: MakeUser) -> User:
    return make_user(name="Öğrenci A")


@pytest.fixture
def as_rep_k(client_for: ClientFor, rep_k: User) -> TestClient:
    return client_for(rep_k)


@pytest.fixture
def as_admin(client_for: ClientFor, admin: User) -> TestClient:
    return client_for(admin)


@pytest.fixture
def as_student(client_for: ClientFor, student: User) -> TestClient:
    return client_for(student)
