"""#31 PR B (profil) testlerinin ortak yardımcıları.

`conftest` adıyla import edilemediği için (pytest prepend modu) burada durur.
"""

from collections.abc import Callable
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.modules.locations.public import LocationOut
from app.modules.users.public import User

PROFILES_API = "/api/v1/profiles"
SETTINGS_API = "/api/v1/profiles/me/settings"
LISTINGS_API = "/api/v1/listings"
CHECKINS_API = "/api/v1/checkins"

# İlan servisinin "şimdi"si (naive UTC). İlanlar bundan sonraya açılır.
T0 = datetime(2026, 12, 16, 10, 0, 0)
# Rozet saatinin "şimdi"si: İstanbul'da 15:00.
BADGE_NOW = datetime(2027, 3, 10, 12, 0, 0)

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]


class Clock:
    """İlan servisinin `_now`'ı; testler saati elle ilerletir."""

    def __init__(self) -> None:
        self.now = T0

    def at(self, hours: int) -> None:
        self.now = T0 + timedelta(hours=hours)


def ok(response, status: int = 200) -> dict:
    assert response.status_code == status, response.text
    return response.json()


def error_code(response, status: int) -> str:
    assert response.status_code == status, response.text
    return response.json()["error"]["code"]


def profile_of(client: TestClient, user: User) -> dict:
    return ok(client.get(f"{PROFILES_API}/{user.id}"))


def hide_location_badges(client: TestClient, hide: bool = True) -> dict:
    return ok(client.put(SETTINGS_API, json={"hide_location_badges": hide}))


def check_in(client: TestClient, place: LocationOut) -> None:
    """`place`'in tam ortasında check-in: lokasyon rozeti ve ilk aktivite rozeti."""
    body = {"location_id": place.id, "latitude": place.latitude, "longitude": place.longitude}
    response = client.post(CHECKINS_API, json=body)
    assert response.status_code == 201, response.text


def open_listing(client: TestClient, *, hours: int = 24, title: str = "Akşam halı saha") -> dict:
    """`T0`'dan `hours` saat sonrasına ilan açar."""
    body = {
        "category": "sport",
        "title": title,
        "description": "İki kişi eksiğiz.",
        "place": "Stadyum yanı halı saha",
        "starts_at": (T0 + timedelta(hours=hours)).isoformat() + "Z",
        "capacity": 2,
    }
    return ok(client.post(LISTINGS_API, json=body), 201)


def listing_summary(listing: dict) -> dict:
    """Profilde bir ilanın beklenen kısa hali (ilan yanıtından)."""
    keys = ("id", "category", "title", "place", "starts_at", "capacity", "participant_count")
    return {key: listing[key] for key in keys}
