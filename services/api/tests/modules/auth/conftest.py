"""T-01 (auth) test yardımcıları.

- `email_sender`: ağ kullanmayan sahte e-posta göndericisi. Gönderilen linkleri saklar,
  `fail = True` yapılınca e-posta servisinin çöktüğünü taklit eder (NFR-09).
- `frozen_clock`: auth modülünün saatini dondurur; oturum/link sürelerini test etmek için
  `frozen_clock.advance(hours=24)` gibi ilerletilir.
- `api`: test DB oturumuna (`db`) ve sahte göndericiye bağlı uygulama istemcisi. Rol
  kontrolünü uçtan uca denemek için yalnızca testlerde var olan korumalı rotalar ekler.
- `auth`: kayıt → doğrulama → giriş akışını kısaltan yardımcı.
- `fast_password_hashing` (kök `tests/conftest.py`): şifre hash maliyetini testlerde düşürür.
  Prod parametreleri `test_auth_security.py` içinde ayrıca doğrulanır.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.modules.auth import clock
from app.modules.auth.email import EmailDeliveryError, get_email_sender
from app.modules.auth.public import CurrentUser, get_current_user, require_roles
from app.modules.users.public import Role

PASSWORD = "Guclu-Sifre-123"
EMAIL = "ayse@itu.edu.tr"
FULL_NAME = "Ayşe Yılmaz"
API = "/api/v1"


@dataclass
class SentEmail:
    to: str
    link: str

    @property
    def token(self) -> str:
        return parse_qs(urlparse(self.link).query)["token"][0]


@dataclass
class FakeEmailSender:
    outbox: list[SentEmail] = field(default_factory=list)
    fail: bool = False

    def send_verification(self, *, to: str, link: str) -> None:
        if self.fail:
            raise EmailDeliveryError("E-posta servisi kapalı (test).")
        self.outbox.append(SentEmail(to=to, link=link))

    def sent_to(self, email: str) -> list[SentEmail]:
        return [m for m in self.outbox if m.to == email]

    def last_token(self, email: str = EMAIL) -> str:
        return self.sent_to(email)[-1].token


class FrozenClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> FrozenClock:
    fake = FrozenClock(datetime(2026, 12, 1, 9, 0, 0))
    monkeypatch.setattr(clock, "utcnow", fake)
    return fake


@pytest.fixture
def email_sender() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture(scope="module")
def _auth_app() -> FastAPI:
    app = create_app()

    # Yalnızca testlerde var olan korumalı rotalar.
    @app.get("/_test/whoami")
    def whoami(user: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
        return {"id": user.id, "email": user.email, "roles": sorted(user.roles)}

    @app.get("/_test/admin-only", dependencies=[Depends(require_roles(Role.ADMIN))])
    def admin_only() -> dict[str, bool]:
        return {"ok": True}

    @app.get(
        "/_test/moderation",
        dependencies=[Depends(require_roles(Role.COMMUNITY_MODERATOR, Role.ADMIN))],
    )
    def moderation() -> dict[str, bool]:
        return {"ok": True}

    return app


def _reset_auth_app(app: FastAPI) -> None:
    app.dependency_overrides.clear()
    if hasattr(app.state, "auth_rate_limiter"):
        delattr(app.state, "auth_rate_limiter")


@pytest.fixture
def api(
    _auth_app: FastAPI,
    db: Session,
    email_sender: FakeEmailSender,
    frozen_clock: FrozenClock,
) -> Iterator[TestClient]:
    _reset_auth_app(_auth_app)
    _auth_app.dependency_overrides[get_db] = lambda: db
    _auth_app.dependency_overrides[get_email_sender] = lambda: email_sender
    try:
        yield TestClient(_auth_app)
    finally:
        _reset_auth_app(_auth_app)


class AuthFlow:
    """Sık kullanılan HTTP adımları. Testler sabitlere ve yardımcılara bunun üzerinden erişir."""

    EMAIL = EMAIL
    PASSWORD = PASSWORD
    FULL_NAME = FULL_NAME
    API = API

    def __init__(self, api: TestClient, sender: FakeEmailSender) -> None:
        self.api = api
        self.sender = sender

    def register(
        self, email: str = EMAIL, password: str = PASSWORD, full_name: str = FULL_NAME
    ) -> Response:
        return self.api.post(
            f"{API}/auth/register",
            json={"email": email, "password": password, "full_name": full_name},
        )

    def verify(self, token: str, password: str = PASSWORD) -> Response:
        return self.api.post(
            f"{API}/auth/verify-email", json={"token": token, "password": password}
        )

    def resend(self, email: str = EMAIL) -> Response:
        return self.api.post(f"{API}/auth/resend-verification", json={"email": email})

    def login(self, email: str = EMAIL, password: str = PASSWORD, client: str = "web") -> Response:
        return self.api.post(
            f"{API}/auth/login", json={"email": email, "password": password, "client": client}
        )

    def refresh(self, refresh_token: str) -> Response:
        return self.api.post(f"{API}/auth/refresh", json={"refresh_token": refresh_token})

    def logout(self, access_token: str) -> Response:
        return self.api.post(f"{API}/auth/logout", headers=bearer(access_token))

    def handoff(self, access_token: str) -> Response:
        return self.api.post(f"{API}/auth/handoff", headers=bearer(access_token))

    def exchange_handoff(self, code: str) -> Response:
        return self.api.post(f"{API}/auth/handoff/exchange", json={"code": code})

    def whoami(self, access_token: str) -> Response:
        return self.api.get("/_test/whoami", headers=bearer(access_token))

    def verified_user(self, email: str = EMAIL, client: str = "web") -> dict[str, Any]:
        """Kayıt + doğrulama + giriş; giriş yanıtını (token'lar) döndürür."""
        assert self.register(email=email).status_code == 201
        assert self.verify(self.sender.last_token(email)).status_code == 200
        response = self.login(email=email, client=client)
        assert response.status_code == 200, response.text
        return response.json()

    def user_id(self, access_token: str) -> int:
        return self.whoami(access_token).json()["id"]

    @staticmethod
    def bearer(access_token: str) -> dict[str, str]:
        return bearer(access_token)

    @staticmethod
    def code(response: Response) -> str:
        """Hata zarfındaki `error.code`."""
        return response.json()["error"]["code"]


def bearer(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture
def auth(api: TestClient, email_sender: FakeEmailSender) -> AuthFlow:
    return AuthFlow(api, email_sender)
