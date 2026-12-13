"""T-08.1 (#26) testlerinin ortak yardımcıları.

`conftest` adıyla import edilemediği için (pytest prepend modu) burada durur.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.modules.users.public import User

EVENTS_API = "/api/v1/events"
LOCATIONS_API = "/api/v1/locations"
CLUBS_API = "/api/v1/clubs"

# Testlerde sunucunun "şimdi"si (events/clock.py dondurulur). Saniye hassasiyeti: MySQL DATETIME.
NOW = datetime(2027, 3, 10, 12, 0, 0)

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]


def iso(moment: datetime) -> str:
    """Naive UTC zamanı istemcinin göndereceği biçimde (saat dilimli ISO 8601) yazar."""
    return moment.replace(tzinfo=UTC).isoformat()


def at(hours: float) -> datetime:
    """`NOW`'dan `hours` saat sonrası (negatifse öncesi), naive UTC."""
    return NOW + timedelta(hours=hours)


def event_body(
    club_id: int,
    location_id: int,
    *,
    start: float = 2,
    end: float = 4,
    title: str = "Tanışma Toplantısı",
    **extra: object,
) -> dict:
    """Etkinlik oluşturma isteği; `start`/`end` NOW'a göre saat."""
    return {
        "club_id": club_id,
        "location_id": location_id,
        "title": title,
        "description": "Yeni dönem tanışma toplantısı.",
        "starts_at": iso(at(start)),
        "ends_at": iso(at(end)),
        **extra,
    }


def error_code(response) -> str:
    return response.json()["error"]["code"]


def ids(response) -> list[int]:
    return [item["id"] for item in response.json()["items"]]
