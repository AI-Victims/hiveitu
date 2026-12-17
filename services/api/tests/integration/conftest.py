"""Entegrasyon testleri (Q-06, #46): gerçek giriş akışıyla ve modüller arası.

Modül testleri `get_current_user`'ı sahte bir kullanıcıyla değiştirir. Buradaki testler bunu
yapmaz: kullanıcı API'den kayıt olur, e-postadaki linkle doğrular, giriş yapar ve gerçek access
token'la istek atar. Böylece token çözme, oturum kontrolü ve rol kontrolü her uçta birlikte denenir.

- `email_sender`: ağ kullanmayan sahte e-posta göndericisi; `fail = True` servisi çökertir (NFR-09).
- `api`: test DB oturumuna (`db`) ve sahte göndericiye bağlı istemci. Başka bağımlılık değişmez.
- `accounts.sign_up(*roles)`: kayıt → doğrulama → (rol) → giriş; `Account` (id, e-posta, token).
- `tokens`: her rol için yalnızca o role sahip bir kullanıcının token'ı.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from integration_support import Accounts, FakeEmailSender
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.email import get_email_sender
from app.modules.users.public import Role


@pytest.fixture
def email_sender() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture
def api(test_app: FastAPI, db: Session, email_sender: FakeEmailSender) -> TestClient:
    test_app.dependency_overrides[get_db] = lambda: db
    test_app.dependency_overrides[get_email_sender] = lambda: email_sender
    return TestClient(test_app)


@pytest.fixture
def accounts(api: TestClient, email_sender: FakeEmailSender, db: Session) -> Accounts:
    return Accounts(api, email_sender, db)


@pytest.fixture
def tokens(accounts: Accounts) -> dict[Role, str]:
    """Her rol için yalnızca o role sahip bir kullanıcının access token'ı."""
    return {role: accounts.sign_up(role).token for role in Role}
