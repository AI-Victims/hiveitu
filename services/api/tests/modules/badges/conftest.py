"""T-09.1 (#29) test fixture'ları.

- `make_user(*roles)`, `client_for(user)`: test DB oturumuna bağlı istemci (kalıp: events).
- Sunucu saati `NOW`'a dondurulur (`badges/clock.py`); `clock_at` başka bir ana taşır.
- `places`: testlere ait iki kampüs lokasyonu (seed'den bağımsız); `make_place` yenisini ekler.
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from badges_testdata import NOW, ClientFor, MakePlace, MakeUser
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.public import CurrentUser, get_current_user
from app.modules.badges import clock
from app.modules.locations.public import LocationOut, create_location
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

_emails = itertools.count(1)
_codes = itertools.count(1)


@pytest.fixture(autouse=True)
def clock_at(monkeypatch: pytest.MonkeyPatch) -> Callable[[datetime], None]:
    """Saati `NOW`'a dondurur; dönen fonksiyon saati başka bir ana (naive UTC) taşır."""

    def _set(moment: datetime) -> None:
        monkeypatch.setattr(clock, "utcnow", lambda: moment)

    _set(NOW)
    return _set


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"rozet{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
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
def make_place(db: Session) -> MakePlace:
    """Yeni bir test lokasyonu ekler; her çağrıda kodu ve adı farklıdır."""

    def _make(
        *,
        latitude: float = 41.105,
        longitude: float = 29.025,
        radius: int = 50,
        category: str = "social",
    ) -> LocationOut:
        number = next(_codes)
        place = create_location(
            db,
            code=f"test-rozet-{number}",
            name=f"Test Noktası {number}",
            category=category,
            latitude=latitude,
            longitude=longitude,
            checkin_radius_m=radius,
        )
        db.commit()
        return place

    return _make


@pytest.fixture
def places(make_place: MakePlace) -> dict[str, LocationOut]:
    """İki test lokasyonu: `kutuphane` (60 m) ve `stadyum` (120 m)."""
    return {
        "kutuphane": make_place(
            latitude=41.103665, longitude=29.021151, radius=60, category="library"
        ),
        "stadyum": make_place(
            latitude=41.101483, longitude=29.023341, radius=120, category="sports"
        ),
    }


@pytest.fixture
def student(make_user: MakeUser) -> User:
    return make_user(name="Öğrenci A")


@pytest.fixture
def other(make_user: MakeUser) -> User:
    return make_user(name="Öğrenci B")
