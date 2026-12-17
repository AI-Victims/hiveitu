"""T-08.1 (#26): etkinlik yayımlama, düzenleme, iptal ve takvim/"şu an" listesi.

FR-30 (yayımla/düzenle/iptal), FR-31 (takvim ve harita), FR-32 (şu an), FR-47 (kulüp temsilcisi),
UC-11 E1 (bitiş başlangıçtan önce), MT-US12-01…07.
"""

from datetime import datetime

import pytest
from events_testdata import EVENTS_API, at, error_code, event_body, ids, iso
from fastapi.testclient import TestClient
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.events.public import (
    location_has_upcoming_events,
    remove_club_representative,
    remove_location_unless_upcoming,
)
from app.modules.events.schemas import InputDatetime
from app.modules.locations.public import get_location, remove_location
from app.modules.users.public import User

# Uç tarihler (#270).
OVERFLOW_HIGH = "9999-12-31T23:59:59-10:00"
OVERFLOW_LOW = "0001-01-01T00:00:00+10:00"
AFTER_MAX_YEAR = "2101-01-01T00:00:00+00:00"
LAST_ALLOWED = "2100-12-31T23:59:59+00:00"


def _create(client: TestClient, body: dict) -> dict:
    response = client.post(EVENTS_API, json=body)
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Yayımlama ve yetki (FR-30, FR-47)
# ---------------------------------------------------------------------------
def test_representative_publishes_an_event_for_own_club(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    body = event_body(clubs["K"], places["kutuphane"], start=2, end=4)
    event = _create(as_rep_k, body)

    assert event["title"] == "Tanışma Toplantısı"
    assert event["description"] == "Yeni dönem tanışma toplantısı."
    assert event["status"] == "active"
    assert event["starts_at"] == iso(at(2)).replace("+00:00", "Z")
    assert event["ends_at"] == iso(at(4)).replace("+00:00", "Z")
    assert event["club"] == {"id": clubs["K"], "name": "Test Kulübü K"}
    assert event["location"] == {
        "id": places["kutuphane"],
        "name": "Test Kütüphanesi",
        "latitude": 41.103665,
        "longitude": 29.021151,
    }
    assert event["can_manage"] is True


def test_times_in_another_offset_are_stored_as_utc(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    body = event_body(clubs["K"], places["kutuphane"])
    body["starts_at"] = "2027-03-10T17:00:00+03:00"
    body["ends_at"] = "2027-03-10T19:30:00+03:00"
    event = _create(as_rep_k, body)
    assert event["starts_at"] == "2027-03-10T14:00:00Z"
    assert event["ends_at"] == "2027-03-10T16:30:00Z"


def test_representative_cannot_publish_for_another_club(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    response = as_rep_k.post(EVENTS_API, json=event_body(clubs["L"], places["kutuphane"]))
    assert response.status_code == 403
    assert error_code(response) == "NOT_CLUB_REPRESENTATIVE"


def test_student_cannot_publish(
    as_student: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    response = as_student.post(EVENTS_API, json=event_body(clubs["K"], places["kutuphane"]))
    assert response.status_code == 403
    assert error_code(response) == "NOT_CLUB_REPRESENTATIVE"


def test_admin_publishes_for_any_club(
    as_admin: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_admin, event_body(clubs["L"], places["stadyum"]))
    assert event["club"]["id"] == clubs["L"]
    assert event["can_manage"] is True


def test_publishing_requires_login(
    client: TestClient, db: Session, clubs: dict[str, int], places: dict[str, int]
) -> None:
    response = client.post(EVENTS_API, json=event_body(clubs["K"], places["kutuphane"]))
    assert response.status_code == 401
    assert error_code(response) == "UNAUTHORIZED"


def test_revoked_representative_can_no_longer_publish(
    db: Session,
    as_rep_k: TestClient,
    rep_k: User,
    clubs: dict[str, int],
    places: dict[str, int],
) -> None:
    """MT-US12-07: temsilcilik geri alınınca o kulüp adına etkinlik açılamaz."""
    _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    remove_club_representative(db, clubs["K"], rep_k.id)
    db.commit()

    response = as_rep_k.post(EVENTS_API, json=event_body(clubs["K"], places["kutuphane"]))
    assert response.status_code == 403
    assert error_code(response) == "NOT_CLUB_REPRESENTATIVE"


def test_unknown_club_is_404(as_admin: TestClient, places: dict[str, int], db: Session) -> None:
    response = as_admin.post(EVENTS_API, json=event_body(999999999, places["kutuphane"]))
    assert response.status_code == 404
    assert error_code(response) == "CLUB_NOT_FOUND"


# ---------------------------------------------------------------------------
# Doğrulama (UC-11 E1, serbest koordinat yok)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("start", "end"), [(4, 2), (3, 3)])
def test_event_ending_before_or_at_its_start_is_rejected(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int], start: int, end: int
) -> None:
    response = as_rep_k.post(
        EVENTS_API, json=event_body(clubs["K"], places["kutuphane"], start=start, end=end)
    )
    assert response.status_code == 422
    assert error_code(response) == "EVENT_ENDS_BEFORE_START"


def test_unknown_location_is_rejected(
    as_rep_k: TestClient, clubs: dict[str, int], db: Session
) -> None:
    response = as_rep_k.post(EVENTS_API, json=event_body(clubs["K"], 999999999))
    assert response.status_code == 422
    assert error_code(response) == "LOCATION_NOT_FOUND"


def test_removed_location_cannot_be_chosen(
    db: Session, as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    remove_location(db, places["stadyum"])
    db.commit()
    response = as_rep_k.post(EVENTS_API, json=event_body(clubs["K"], places["stadyum"]))
    assert response.status_code == 422
    assert error_code(response) == "LOCATION_NOT_FOUND"


@pytest.mark.parametrize(
    "extra",
    [
        {"latitude": 41.1, "longitude": 29.02},  # serbest koordinat alanı yok
        {"title": ""},
        {"title": "x" * 201},
        {"starts_at": "2027-03-10T14:00:00"},  # saat dilimsiz zaman kabul edilmez
        {"starts_at": OVERFLOW_HIGH},  # UTC'de 9999'u aşar (#270)
        {"starts_at": OVERFLOW_LOW},  # UTC'de 1. yılın öncesine düşer (#270)
        {"starts_at": AFTER_MAX_YEAR},  # 2100 üst sınırı (#270)
    ],
)
def test_invalid_input_is_422(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int], extra: dict
) -> None:
    response = as_rep_k.post(EVENTS_API, json=event_body(clubs["K"], places["kutuphane"], **extra))
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# Uç tarihler (#270): taşma 500 değil 422; 2100 yılından sonrası kabul edilmez.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("value", [OVERFLOW_HIGH, OVERFLOW_LOW, AFTER_MAX_YEAR])
def test_input_datetime_rejects_out_of_range_values(value: str) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(InputDatetime).validate_python(value)


def test_input_datetime_limit_applies_in_utc() -> None:
    """`2101-01-01T01:00+03:00` UTC'de hâlâ 2100'dür: kabul edilir."""
    adapter = TypeAdapter(InputDatetime)
    assert adapter.validate_python("2101-01-01T01:00:00+03:00") == datetime(2100, 12, 31, 22, 0)
    assert adapter.validate_python(LAST_ALLOWED) == datetime(2100, 12, 31, 23, 59, 59)


def test_event_in_the_last_allowed_year_is_accepted(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    body = event_body(clubs["K"], places["kutuphane"])
    body.update(starts_at="2100-12-31T20:00:00+00:00", ends_at=LAST_ALLOWED)
    event = _create(as_rep_k, body)
    assert event["ends_at"] == "2100-12-31T23:59:59Z"


@pytest.mark.parametrize("field", ["starts_at", "ends_at"])
@pytest.mark.parametrize("value", [OVERFLOW_HIGH, OVERFLOW_LOW, AFTER_MAX_YEAR])
def test_edit_with_out_of_range_time_is_422(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int], field: str, value: str
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    response = as_rep_k.patch(f"{EVENTS_API}/{event['id']}", json={field: value})
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# Düzenleme ve iptal (UC-11 A1, MT-US12-03)
# ---------------------------------------------------------------------------
def test_representative_edits_time_and_location(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    response = as_rep_k.patch(
        f"{EVENTS_API}/{event['id']}",
        json={
            "location_id": places["stadyum"],
            "starts_at": iso(at(5)),
            "ends_at": iso(at(7)),
            "title": "Yeni Saat",
        },
    )
    assert response.status_code == 200, response.text
    edited = response.json()
    assert edited["location"]["id"] == places["stadyum"]
    assert edited["starts_at"] == iso(at(5)).replace("+00:00", "Z")
    assert edited["title"] == "Yeni Saat"
    assert edited["description"] == "Yeni dönem tanışma toplantısı."

    detail = as_rep_k.get(f"{EVENTS_API}/{event['id']}").json()
    assert detail["location"]["id"] == places["stadyum"]


def test_edit_that_moves_the_end_before_the_start_is_rejected(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"], start=2, end=4))
    response = as_rep_k.patch(f"{EVENTS_API}/{event['id']}", json={"ends_at": iso(at(1))})
    assert response.status_code == 422
    assert error_code(response) == "EVENT_ENDS_BEFORE_START"


def test_edit_to_a_removed_location_is_rejected(
    db: Session, as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    remove_location(db, places["stadyum"])
    db.commit()
    response = as_rep_k.patch(
        f"{EVENTS_API}/{event['id']}", json={"location_id": places["stadyum"]}
    )
    assert response.status_code == 422
    assert error_code(response) == "LOCATION_NOT_FOUND"


@pytest.mark.parametrize("field", ["title", "starts_at", "location_id"])
def test_edit_with_explicit_null_is_422(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int], field: str
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    response = as_rep_k.patch(f"{EVENTS_API}/{event['id']}", json={field: None})
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"


def test_edit_cannot_move_the_event_to_another_club(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    response = as_rep_k.patch(f"{EVENTS_API}/{event['id']}", json={"club_id": clubs["L"]})
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"


def test_representative_of_another_club_cannot_edit_or_cancel(
    as_admin: TestClient, as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_admin, event_body(clubs["L"], places["kutuphane"]))
    edit = as_rep_k.patch(f"{EVENTS_API}/{event['id']}", json={"title": "Ele geçirildi"})
    assert edit.status_code == 403
    assert error_code(edit) == "NOT_CLUB_REPRESENTATIVE"
    cancel = as_rep_k.post(f"{EVENTS_API}/{event['id']}/cancel")
    assert cancel.status_code == 403
    assert error_code(cancel) == "NOT_CLUB_REPRESENTATIVE"


def test_student_cannot_edit_or_cancel(
    as_rep_k: TestClient, as_student: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    assert as_student.patch(f"{EVENTS_API}/{event['id']}", json={"title": "x"}).status_code == 403
    assert as_student.post(f"{EVENTS_API}/{event['id']}/cancel").status_code == 403


def test_admin_edits_and_cancels_any_event(
    as_admin: TestClient, as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    assert as_admin.patch(f"{EVENTS_API}/{event['id']}", json={"title": "Y"}).status_code == 200
    assert as_admin.post(f"{EVENTS_API}/{event['id']}/cancel").status_code == 200


def test_cancelled_event_is_hidden_from_lists_but_detail_shows_it(
    as_rep_k: TestClient, as_student: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    response = as_rep_k.post(f"{EVENTS_API}/{event['id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

    assert event["id"] not in ids(as_student.get(EVENTS_API))
    detail = as_student.get(f"{EVENTS_API}/{event['id']}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "cancelled"


def test_cancelled_event_cannot_be_edited_or_cancelled_again(
    as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    as_rep_k.post(f"{EVENTS_API}/{event['id']}/cancel")

    edit = as_rep_k.patch(f"{EVENTS_API}/{event['id']}", json={"title": "Geri dön"})
    assert edit.status_code == 409
    assert error_code(edit) == "EVENT_CANCELLED"
    again = as_rep_k.post(f"{EVENTS_API}/{event['id']}/cancel")
    assert again.status_code == 409
    assert error_code(again) == "EVENT_CANCELLED"


def test_unknown_event_is_404(as_admin: TestClient, db: Session) -> None:
    for response in (
        as_admin.get(f"{EVENTS_API}/999999999"),
        as_admin.patch(f"{EVENTS_API}/999999999", json={"title": "x"}),
        as_admin.post(f"{EVENTS_API}/999999999/cancel"),
    ):
        assert response.status_code == 404
        assert error_code(response) == "EVENT_NOT_FOUND"


def test_edit_and_cancel_require_login(
    client: TestClient, as_rep_k: TestClient, clubs: dict[str, int], places: dict[str, int]
) -> None:
    event = _create(as_rep_k, event_body(clubs["K"], places["kutuphane"]))
    assert client.patch(f"{EVENTS_API}/{event['id']}", json={"title": "x"}).status_code == 401
    assert client.post(f"{EVENTS_API}/{event['id']}/cancel").status_code == 401
    assert client.get(f"{EVENTS_API}/{event['id']}").status_code == 401


# ---------------------------------------------------------------------------
# Liste: takvim, harita ve "şu an" (FR-31, FR-32)
# ---------------------------------------------------------------------------
@pytest.fixture
def timeline(as_admin: TestClient, clubs: dict[str, int], places: dict[str, int]) -> dict[str, int]:
    """NOW'a göre: bitmiş, şu an süren, az önce başlayan, birazdan başlayacak, ileride ve
    şu an sürerken iptal edilen etkinlikler."""
    spans = {
        "ended": (-5, -1),
        "ends_now": (-3, 0),  # bitişi tam şimdi: artık sürmüyor
        "ongoing": (-1, 1),
        "starts_now": (0, 2),  # başlangıcı tam şimdi: sürüyor
        "soon": (1, 3),
        "next_week": (24 * 7, 24 * 7 + 2),
        "cancelled": (-1, 2),
    }
    created = {}
    for name, (start, end) in spans.items():
        club = clubs["L"] if name == "next_week" else clubs["K"]
        place = places["stadyum"] if name == "soon" else places["kutuphane"]
        created[name] = _create(
            as_admin, event_body(club, place, start=start, end=end, title=name)
        )["id"]
    as_admin.post(f"{EVENTS_API}/{created['cancelled']}/cancel")
    return created


def test_happening_now_returns_only_running_events(
    as_student: TestClient, timeline: dict[str, int]
) -> None:
    response = as_student.get(EVENTS_API, params={"happening_now": "true"})
    assert response.status_code == 200
    assert ids(response) == [timeline["ongoing"], timeline["starts_now"]]


def test_default_list_shows_events_that_have_not_ended_in_start_order(
    as_student: TestClient, timeline: dict[str, int]
) -> None:
    response = as_student.get(EVENTS_API)
    assert response.status_code == 200
    assert ids(response) == [
        timeline["ongoing"],
        timeline["starts_now"],
        timeline["soon"],
        timeline["next_week"],
    ]
    item = response.json()["items"][0]
    assert item["can_manage"] is False
    assert {"club", "location", "starts_at", "ends_at", "status"} <= item.keys()


def test_calendar_range_returns_events_overlapping_it(
    as_student: TestClient, timeline: dict[str, int]
) -> None:
    response = as_student.get(EVENTS_API, params={"from": iso(at(-4)), "to": iso(at(0.5))})
    assert response.status_code == 200
    assert ids(response) == [
        timeline["ended"],
        timeline["ends_now"],
        timeline["ongoing"],
        timeline["starts_now"],
    ]


def test_calendar_range_in_another_offset_is_compared_in_utc(
    as_student: TestClient, timeline: dict[str, int]
) -> None:
    """`from=17:30+03:00` UTC'de 14:30'dur: 15:00'te biten `soon` dahil, 14:00'te biten değil."""
    response = as_student.get(EVENTS_API, params={"from": "2027-03-10T17:30:00+03:00"})
    assert response.status_code == 200
    assert ids(response) == [timeline["soon"], timeline["next_week"]]


def test_calendar_range_without_a_time_zone_is_422(as_student: TestClient, db: Session) -> None:
    response = as_student.get(EVENTS_API, params={"from": "2027-03-10T12:00:00"})
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"


@pytest.mark.parametrize("param", ["from", "to"])
@pytest.mark.parametrize("value", [OVERFLOW_HIGH, OVERFLOW_LOW, AFTER_MAX_YEAR])
def test_calendar_range_out_of_range_is_422(
    as_student: TestClient, db: Session, param: str, value: str
) -> None:
    """Uç tarih 500 değil 422 döner (#270)."""
    response = as_student.get(EVENTS_API, params={param: value})
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"


def test_range_where_to_is_not_after_from_is_rejected(as_student: TestClient, db: Session) -> None:
    response = as_student.get(EVENTS_API, params={"from": iso(at(2)), "to": iso(at(1))})
    assert response.status_code == 422
    assert error_code(response) == "INVALID_RANGE"


def test_filters_by_location_and_club(
    as_student: TestClient, timeline: dict[str, int], clubs: dict[str, int], places: dict[str, int]
) -> None:
    by_place = as_student.get(EVENTS_API, params={"location_id": places["stadyum"]})
    assert ids(by_place) == [timeline["soon"]]
    by_club = as_student.get(EVENTS_API, params={"club_id": clubs["L"]})
    assert ids(by_club) == [timeline["next_week"]]


def test_list_is_paginated_with_a_cursor(as_student: TestClient, timeline: dict[str, int]) -> None:
    first = as_student.get(EVENTS_API, params={"limit": 3}).json()
    assert len(first["items"]) == 3
    assert first["next_cursor"]
    second = as_student.get(EVENTS_API, params={"limit": 3, "cursor": first["next_cursor"]})
    assert [item["id"] for item in first["items"]] + ids(second) == [
        timeline["ongoing"],
        timeline["starts_now"],
        timeline["soon"],
        timeline["next_week"],
    ]
    assert second.json()["next_cursor"] is None


def test_list_requires_login(client: TestClient, db: Session) -> None:
    response = client.get(EVENTS_API)
    assert response.status_code == 401


def test_can_manage_follows_the_caller(
    as_rep_k: TestClient, as_admin: TestClient, timeline: dict[str, int]
) -> None:
    rep_view = {item["id"]: item["can_manage"] for item in as_rep_k.get(EVENTS_API).json()["items"]}
    assert rep_view[timeline["ongoing"]] is True  # K kulübü
    assert rep_view[timeline["next_week"]] is False  # L kulübü
    admin_view = as_admin.get(EVENTS_API).json()["items"]
    assert all(item["can_manage"] for item in admin_view)


# ---------------------------------------------------------------------------
# #34 için public arayüz (FR-45: yaklaşan etkinliği olan nokta kaldırılamaz)
# ---------------------------------------------------------------------------
def test_location_has_upcoming_events(
    db: Session, timeline: dict[str, int], places: dict[str, int], as_admin: TestClient
) -> None:
    assert location_has_upcoming_events(db, places["kutuphane"]) is True
    assert location_has_upcoming_events(db, places["stadyum"]) is True  # "soon"

    as_admin.post(f"{EVENTS_API}/{timeline['soon']}/cancel")
    assert location_has_upcoming_events(db, places["stadyum"]) is False


def test_remove_location_unless_upcoming(
    db: Session, timeline: dict[str, int], places: dict[str, int], as_admin: TestClient
) -> None:
    """FR-45, MT-US12-08: yaklaşan etkinliği olan nokta kaldırılamaz; olmayan kaldırılır."""
    with pytest.raises(ConflictError) as busy:
        remove_location_unless_upcoming(db, places["stadyum"])
    assert busy.value.code == "LOCATION_HAS_UPCOMING_EVENTS"
    assert get_location(db, places["stadyum"]) is not None

    as_admin.post(f"{EVENTS_API}/{timeline['soon']}/cancel")
    remove_location_unless_upcoming(db, places["stadyum"])
    assert get_location(db, places["stadyum"]) is None

    with pytest.raises(NotFoundError) as gone:
        remove_location_unless_upcoming(db, places["stadyum"])
    assert gone.value.code == "LOCATION_NOT_FOUND"
