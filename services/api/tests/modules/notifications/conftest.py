"""T-10.1 (notifications) test fixture'ları.

- `make_user(name=...)`: veritabanında e-postası doğrulanmış gerçek bir kullanıcı oluşturur
  (bildirim satırları `users.id`'ye bağlı).
- `client_for(user)`: test DB oturumuna bağlı, o kullanıcı olarak istek atan istemci.
- `clock`: bildirim servisinin saatini elle ilerletir (sıralama ve okundu zamanı testleri).
Kimliksiz istekler için kök `client` fixture'ı kullanılır.
"""

import itertools
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from notifications_testdata import T0, ClientFor, Clock, MakeUser
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.public import CurrentUser, get_current_user
from app.modules.notifications import service
from app.modules.users.public import User, create_user, mark_email_verified

_emails = itertools.count(1)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    c = Clock(T0)
    monkeypatch.setattr(service, "_now", c)
    return c


@pytest.fixture
def make_user(db: Session) -> MakeUser:
    def _make(name: str = "Öğrenci") -> User:
        user = create_user(
            db,
            email=f"bildirim{next(_emails)}@itu.edu.tr",
            full_name=name,
            password_hash="x",
        )
        mark_email_verified(db, user, at=datetime.now(UTC))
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
def alice(make_user: MakeUser) -> User:
    return make_user(name="Ayşe Alıcı")


@pytest.fixture
def bob(make_user: MakeUser) -> User:
    return make_user(name="Bora Yapan")


@pytest.fixture
def as_alice(client_for: ClientFor, alice: User) -> TestClient:
    return client_for(alice)
