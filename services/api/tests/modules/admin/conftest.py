"""T-12.1 (#34) admin testleri.

Kullanıcılar gerçekten giriş yapar: rol değişikliğinin bir sonraki istekte geçerli olması ve
askıya almanın oturumu kapatması (FR-43) ancak gerçek access token'la denenebilir.

- `api`: test DB oturumuna bağlı istemci.
- `sign_in(*roles)`: verilen rollerle doğrulanmış kullanıcı açar ve giriş yapar.
- `admin`: istekleri yapan yönetici.
- `set_config_threshold(n)`: `PETITION_SIGNATURE_THRESHOLD` ayarı; her test ayarsız başlar.
"""

import itertools
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import pytest
from admin_testdata import API, Person
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.modules.auth import security
from app.modules.users.public import Role, create_user, mark_email_verified, set_user_roles

PASSWORD = "Guclu-Sifre-123"

_emails = itertools.count(1)


@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(security, "PASSWORD_HASH_PARAMS", security.ScryptParams(n=2**14, r=8, p=1))


@pytest.fixture(autouse=True)
def set_config_threshold(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[int | None], None]]:
    def _set(value: int | None) -> None:
        monkeypatch.setenv("PETITION_SIGNATURE_THRESHOLD", "" if value is None else str(value))
        get_settings.cache_clear()

    _set(None)
    yield _set
    get_settings.cache_clear()


@pytest.fixture
def api(db: Session) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


@pytest.fixture
def sign_in(api: TestClient, db: Session) -> Callable[..., Person]:
    def _sign_in(*roles: Role, name: str = "Test Öğrenci") -> Person:
        user = create_user(
            db,
            email=f"admin-test{next(_emails)}@itu.edu.tr",
            full_name=name,
            password_hash=security.hash_password(PASSWORD),
        )
        mark_email_verified(db, user, at=datetime.now(UTC).replace(tzinfo=None))
        set_user_roles(db, user.id, roles or (Role.STUDENT,))
        response = api.post(
            f"{API}/auth/login", json={"email": user.email, "password": PASSWORD, "client": "web"}
        )
        assert response.status_code == 200, response.text
        tokens = response.json()
        return Person(
            id=user.id,
            email=user.email,
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
            refresh_token=tokens["refresh_token"],
        )

    return _sign_in


@pytest.fixture
def admin(sign_in: Callable[..., Person]) -> Person:
    return sign_in(Role.STUDENT, Role.ADMIN, name="Yönetici Test")
