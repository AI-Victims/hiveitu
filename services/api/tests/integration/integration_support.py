"""Entegrasyon testlerinin ortak yardımcıları (Q-06, #46). Fixture'lar `conftest.py`'de."""

import itertools
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.orm import Session

from app.modules.auth.email import EmailDeliveryError
from app.modules.courses.public import import_course_csv, set_current_term
from app.modules.users.public import Role, set_user_roles

API = "/api/v1"
PASSWORD = "Guclu-Sifre-123"

_emails = itertools.count(1)


@dataclass
class FakeEmailSender:
    links: dict[str, list[str]] = field(default_factory=dict)
    fail: bool = False

    def send_verification(self, *, to: str, link: str) -> None:
        if self.fail:
            raise EmailDeliveryError("E-posta servisi kapalı (test).")
        self.links.setdefault(to, []).append(link)

    def last_token(self, email: str) -> str:
        return parse_qs(urlparse(self.links[email][-1]).query)["token"][0]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def code(response: Response) -> str:
    """F-02 hata zarfındaki `error.code`."""
    return response.json()["error"]["code"]


@dataclass(frozen=True)
class Account:
    id: int
    email: str
    token: str

    @property
    def headers(self) -> dict[str, str]:
        return bearer(self.token)


class Accounts:
    def __init__(self, api: TestClient, sender: FakeEmailSender, db: Session) -> None:
        self.api = api
        self.sender = sender
        self.db = db

    @staticmethod
    def new_email() -> str:
        return f"entegrasyon{next(_emails)}@itu.edu.tr"

    def register(self, email: str, full_name: str = "Test Öğrenci") -> Response:
        return self.api.post(
            f"{API}/auth/register",
            json={"email": email, "password": PASSWORD, "full_name": full_name},
        )

    def verify(self, email: str) -> Response:
        return self.api.post(
            f"{API}/auth/verify-email",
            json={"token": self.sender.last_token(email), "password": PASSWORD},
        )

    def login(self, email: str) -> Response:
        return self.api.post(
            f"{API}/auth/login", json={"email": email, "password": PASSWORD, "client": "web"}
        )

    def sign_up(self, *roles: Role, full_name: str = "Test Öğrenci") -> Account:
        """Kayıt → doğrulama → giriş. Rol verilirse kullanıcı yalnızca o rollere sahip olur."""
        email = self.new_email()
        registered = self.register(email, full_name)
        assert registered.status_code == 201, registered.text
        user_id = registered.json()["user"]["id"]
        assert self.verify(email).status_code == 200
        if roles:
            set_user_roles(self.db, user_id, set(roles))
            self.db.commit()
        logged_in = self.login(email)
        assert logged_in.status_code == 200, logged_in.text
        return Account(id=user_id, email=email, token=logged_in.json()["access_token"])


TERM = "2026-2027-bahar"
CSV = (
    "course_code,course_name,crn,instructor\r\n"
    "BLG 101E,Bilgisayar Mühendisliğine Giriş,21345,Ayşe Yılmaz\r\n"
    "MAT 103E,Matematik I,22001,Zeynep Kaya\r\n"
).encode()


def load_courses(db: Session) -> None:
    """Güncel döneme iki ders yükler (admin CSV ucu henüz yok, #34)."""
    import_course_csv(db, term_code=TERM, term_name="2026–2027 Bahar", data=CSV)
    set_current_term(db, TERM)
    db.commit()
