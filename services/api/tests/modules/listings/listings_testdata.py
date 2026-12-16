"""T-07.1 (#23) testlerinin ortak yardımcıları.

`conftest` adıyla import edilemediği için (pytest prepend modu) burada durur.
"""

from collections.abc import Callable
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.modules.users.public import User

API = "/api/v1/listings"
# Servisin "şimdi"si (naive UTC). İlanlar bundan sonraya açılır.
T0 = datetime(2026, 12, 16, 10, 0, 0)

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]


class Clock:
    """Servisin `_now`'ı; testler saati elle ilerletir."""

    def __init__(self) -> None:
        self.now = T0

    def at(self, seconds: int) -> None:
        self.now = T0 + timedelta(seconds=seconds)


def iso(when: datetime) -> str:
    """Naive UTC zamanı saat dilimli ISO 8601 metnine çevirir (istek gövdesi için)."""
    return when.isoformat() + "Z"


def later(hours: int = 24) -> str:
    return iso(T0 + timedelta(hours=hours))


def listing_body(**overrides: object) -> dict:
    body: dict = {
        "category": "sport",
        "title": "Akşam halı saha",
        "description": "İki kişi eksiğiz.",
        "place": "Stadyum yanı halı saha",
        "starts_at": later(),
        "capacity": 2,
    }
    body.update(overrides)
    return body


def create_listing(client: TestClient, **overrides: object) -> dict:
    response = client.post(API, json=listing_body(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def ok(response, status: int = 200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def error_code(response, status: int) -> str:
    assert response.status_code == status, response.text
    return response.json()["error"]["code"]
