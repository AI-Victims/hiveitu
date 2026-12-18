"""T-12.3 (#218, FR-45): yönetici kampüs noktası ekler, düzenler, kaldırır.

Süren veya yaklaşan etkinliği olan nokta kaldırılamaz (MT-US12-08). Kaldırma kilitli ve
etkinlik açmayla yarışmaz; o yarış `tests/modules/events/test_events_location_race.py`'de.
"""

from datetime import timedelta

import pytest
from admin_testdata import ADMIN_API, API, error
from sqlalchemy.orm import Session

from app.modules.events import clock
from app.modules.events.models import Event, EventStatus
from app.modules.events.public import add_club_representative, create_club
from app.modules.users.public import Role

LOCATIONS = f"{ADMIN_API}/locations"
NEW = {
    "code": "yeni-bina",
    "name": "Yeni Bina",
    "category": "academic",
    "latitude": 41.105,
    "longitude": 29.024,
    "checkin_radius_m": 60,
}


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch):
    now = clock.utcnow()
    monkeypatch.setattr(clock, "utcnow", lambda: now)
    return now


def _create(api, admin, **changes):
    return api.post(LOCATIONS, json={**NEW, **changes}, headers=admin.headers)


def test_admin_adds_a_location_students_then_see(api, admin, sign_in) -> None:
    created = _create(api, admin)

    assert created.status_code == 201, created.text
    body = created.json()
    assert {k: body[k] for k in NEW} == NEW
    listed = api.get(f"{API}/locations/{body['id']}", headers=sign_in().headers)
    assert listed.status_code == 200
    assert listed.json()["name"] == "Yeni Bina"


def test_location_code_must_be_unique(api, admin) -> None:
    assert _create(api, admin).status_code == 201

    assert error(_create(api, admin, name="Başka")) == (409, "LOCATION_CODE_TAKEN")


@pytest.mark.parametrize(
    "changes",
    [
        {"code": "Büyük Harf"},
        {"code": ""},
        {"code": "a" * 49},
        {"name": ""},
        {"name": "a" * 121},
        {"category": "uzay"},
        {"latitude": 91},
        {"longitude": -181},
        {"checkin_radius_m": 9},
        {"checkin_radius_m": 501},
        {"code": None},
        {"id": 7},
    ],
)
def test_invalid_location_is_rejected(api, admin, changes) -> None:
    assert error(_create(api, admin, **changes)) == (422, "VALIDATION_ERROR")


def test_admin_edits_only_the_given_fields(api, admin) -> None:
    location_id = _create(api, admin).json()["id"]

    changed = api.patch(
        f"{LOCATIONS}/{location_id}",
        json={"name": "Yeni Bina (B Blok)", "checkin_radius_m": 90},
        headers=admin.headers,
    )

    assert changed.status_code == 200, changed.text
    assert changed.json() == {
        **NEW,
        "id": location_id,
        "name": "Yeni Bina (B Blok)",
        "checkin_radius_m": 90,
    }


@pytest.mark.parametrize(
    "body", [{"code": "baska-kod"}, {"latitude": 100}, {"name": ""}, {"category": "uzay"}]
)
def test_invalid_edit_is_rejected(api, admin, body) -> None:
    location_id = _create(api, admin).json()["id"]

    response = api.patch(f"{LOCATIONS}/{location_id}", json=body, headers=admin.headers)

    assert error(response) == (422, "VALIDATION_ERROR")


def test_unknown_location_cannot_be_edited_or_removed(api, admin) -> None:
    assert error(api.patch(f"{LOCATIONS}/999999", json={"name": "X"}, headers=admin.headers)) == (
        404,
        "LOCATION_NOT_FOUND",
    )
    assert error(api.delete(f"{LOCATIONS}/999999", headers=admin.headers)) == (
        404,
        "LOCATION_NOT_FOUND",
    )


def test_removed_location_disappears(api, admin, sign_in) -> None:
    location_id = _create(api, admin).json()["id"]

    removed = api.delete(f"{LOCATIONS}/{location_id}", headers=admin.headers)

    assert removed.status_code == 204, removed.text
    student = sign_in()
    assert error(api.get(f"{API}/locations/{location_id}", headers=student.headers)) == (
        404,
        "LOCATION_NOT_FOUND",
    )
    assert error(api.delete(f"{LOCATIONS}/{location_id}", headers=admin.headers)) == (
        404,
        "LOCATION_NOT_FOUND",
    )
    # Kısa ad kalıcıdır: kaldırılmış noktanınki yeniden kullanılamaz.
    assert error(_create(api, admin)) == (409, "LOCATION_CODE_TAKEN")


def _event(db: Session, location_id: int, *, start: float, end: float, status=EventStatus.ACTIVE):
    club = create_club(db, name=f"Kulüp {location_id} {start} {status}")
    now = clock.utcnow()
    db.add(
        Event(
            club_id=club.id,
            location_id=location_id,
            title="Etkinlik",
            description="",
            starts_at=now + timedelta(hours=start),
            ends_at=now + timedelta(hours=end),
            status=status.value,
            created_at=now,
            updated_at=now,
        )
    )
    db.commit()


@pytest.mark.parametrize(("start", "end"), [(2, 4), (-1, 1)], ids=["yaklaşan", "süren"])
def test_location_with_an_upcoming_or_running_event_is_kept(api, admin, db, start, end) -> None:
    location_id = _create(api, admin).json()["id"]
    _event(db, location_id, start=start, end=end)

    response = api.delete(f"{LOCATIONS}/{location_id}", headers=admin.headers)

    assert error(response) == (409, "LOCATION_HAS_UPCOMING_EVENTS")
    assert api.get(f"{API}/locations/{location_id}", headers=admin.headers).status_code == 200


def test_location_with_only_past_or_cancelled_events_is_removed(api, admin, db) -> None:
    location_id = _create(api, admin).json()["id"]
    _event(db, location_id, start=-5, end=-3)
    _event(db, location_id, start=2, end=4, status=EventStatus.CANCELLED)

    assert api.delete(f"{LOCATIONS}/{location_id}", headers=admin.headers).status_code == 204


def test_new_location_can_host_a_club_event(api, admin, sign_in, db) -> None:
    """Eklenen nokta etkinlik açmada hemen kullanılabilir (FR-45 kabul ölçütü)."""
    location_id = _create(api, admin).json()["id"]
    rep = sign_in(Role.STUDENT)
    club = create_club(db, name="Nokta Kulübü")
    add_club_representative(db, club.id, rep.id)
    db.commit()
    now = clock.utcnow()

    created = api.post(
        f"{API}/events",
        json={
            "club_id": club.id,
            "location_id": location_id,
            "title": "Açılış",
            "starts_at": (now + timedelta(hours=2)).isoformat() + "Z",
            "ends_at": (now + timedelta(hours=3)).isoformat() + "Z",
        },
        headers=rep.headers,
    )

    assert created.status_code == 201, created.text
