"""T-07.1 (#23): ilan açma, listeleme, düzenleme ve iptal (FR-28, UC-10).

Katılma ve ayrılma `test_listings_participation.py`'de, kapasite yarışları
`test_listings_race.py`'dedir.
"""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from listings_testdata import (
    API,
    T0,
    Clock,
    create_listing,
    error_code,
    iso,
    later,
    listing_body,
    ok,
)
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.modules.listings.models import Listing
from app.modules.listings.schemas import InputDatetime
from app.modules.users.public import User

# Uç tarihler (#270).
OVERFLOW_HIGH = "9999-12-31T23:59:59-10:00"
OVERFLOW_LOW = "0001-01-01T00:00:00+10:00"
AFTER_MAX_YEAR = "2101-01-01T00:00:00+00:00"
LAST_ALLOWED = "2100-12-31T23:59:59+00:00"


def _remove(db: Session, listing_id: int) -> None:
    """Moderatörün kaldırması (#23 PR 2) gelene kadar satır doğrudan işaretlenir."""
    db.execute(update(Listing).where(Listing.id == listing_id).values(removed_at=T0))
    db.commit()


# --- Kimlik ve rol --------------------------------------------------------------------------------
_ENDPOINTS = [
    ("GET", ""),
    ("POST", ""),
    ("GET", "/{id}"),
    ("PATCH", "/{id}"),
    ("POST", "/{id}/cancel"),
    ("POST", "/{id}/join"),
    ("POST", "/{id}/leave"),
]


@pytest.mark.parametrize(("method", "path"), _ENDPOINTS)
def test_every_endpoint_requires_login(
    client: TestClient, db: Session, as_author: TestClient, method: str, path: str
) -> None:
    listing = create_listing(as_author)
    body = listing_body() if method != "GET" else None

    response = client.request(method, API + path.format(id=listing["id"]), json=body)

    assert error_code(response, 401) == "UNAUTHORIZED"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "", listing_body()),
        ("PATCH", "/{id}", {"title": "Yeni"}),
        ("POST", "/{id}/cancel", None),
        ("POST", "/{id}/join", None),
        ("POST", "/{id}/leave", None),
    ],
)
def test_writes_need_the_student_role(
    as_author: TestClient, as_club_only: TestClient, method: str, path: str, body: dict | None
) -> None:
    listing = create_listing(as_author)

    response = as_club_only.request(method, API + path.format(id=listing["id"]), json=body)

    assert error_code(response, 403) == "FORBIDDEN"


def test_reading_needs_only_a_login(as_author: TestClient, as_club_only: TestClient) -> None:
    listing = create_listing(as_author)

    assert ok(as_club_only.get(f"{API}/{listing['id']}"))["id"] == listing["id"]
    assert [item["id"] for item in ok(as_club_only.get(API))["items"]] == [listing["id"]]


# --- Açma (FR-28, UC-10) --------------------------------------------------------------------------
def test_create_returns_the_listing_owned_by_its_author(
    as_author: TestClient, author: User
) -> None:
    listing = create_listing(as_author, starts_at="2026-12-17T21:30:00+03:00")

    assert listing["category"] == "sport"
    assert listing["title"] == "Akşam halı saha"
    assert listing["description"] == "İki kişi eksiğiz."
    assert listing["place"] == "Stadyum yanı halı saha"
    assert listing["starts_at"] == "2026-12-17T18:30:00Z"
    assert listing["capacity"] == 2
    assert listing["participant_count"] == 0
    assert listing["status"] == "active"
    assert listing["is_removed"] is False
    assert listing["author"] == {"id": author.id, "full_name": "Ayşe Açan"}
    assert listing["can_manage"] is True
    assert listing["is_participant"] is False
    assert listing["participants"] == []


@pytest.mark.parametrize("category", ["sport", "game", "other"])
def test_each_category_can_be_created(as_author: TestClient, category: str) -> None:
    assert create_listing(as_author, category=category)["category"] == category


@pytest.mark.parametrize(
    "starts_at",
    [iso(T0), iso(T0 - timedelta(minutes=1))],
    ids=["now", "past"],
)
def test_create_rejects_a_time_that_is_not_in_the_future(
    as_author: TestClient, starts_at: str
) -> None:
    response = as_author.post(API, json=listing_body(starts_at=starts_at))

    assert error_code(response, 422) == "LISTING_IN_PAST"


@pytest.mark.parametrize(
    "overrides",
    [
        {"category": "book"},
        {"title": "   "},
        {"title": "x" * 121},
        {"place": ""},
        {"place": "x" * 201},
        {"description": "x" * 2001},
        {"capacity": 0},
        {"capacity": 101},
        {"starts_at": "2026-12-17T18:00:00"},
        {"starts_at": OVERFLOW_HIGH},
        {"starts_at": OVERFLOW_LOW},
        {"starts_at": AFTER_MAX_YEAR},
        {"price": 100},
        {"payment_url": "https://example.com"},
        {"file_id": 3},
    ],
    ids=[
        "category",
        "blank-title",
        "long-title",
        "blank-place",
        "long-place",
        "long-description",
        "capacity-0",
        "capacity-101",
        "naive-time",
        "overflow-high",
        "overflow-low",
        "after-2100",
        "price",
        "payment",
        "file",
    ],
)
def test_create_rejects_invalid_input(as_author: TestClient, overrides: dict) -> None:
    response = as_author.post(API, json=listing_body(**overrides))

    assert error_code(response, 422) == "VALIDATION_ERROR"


# --- Uç tarihler (#270): taşma 500 değil 422; 2100 yılından sonrası kabul edilmez ---------------
@pytest.mark.parametrize("value", [OVERFLOW_HIGH, OVERFLOW_LOW, AFTER_MAX_YEAR])
def test_input_datetime_rejects_out_of_range_values(value: str) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(InputDatetime).validate_python(value)


def test_input_datetime_limit_applies_in_utc() -> None:
    """`2101-01-01T01:00+03:00` UTC'de hâlâ 2100'dür: kabul edilir."""
    adapter = TypeAdapter(InputDatetime)
    assert adapter.validate_python("2101-01-01T01:00:00+03:00") == datetime(2100, 12, 31, 22, 0)
    assert adapter.validate_python(LAST_ALLOWED) == datetime(2100, 12, 31, 23, 59, 59)


def test_create_accepts_the_last_allowed_second(as_author: TestClient) -> None:
    listing = create_listing(as_author, starts_at=LAST_ALLOWED)

    assert listing["starts_at"] == "2100-12-31T23:59:59Z"


def test_create_requires_the_fields(as_author: TestClient) -> None:
    for field in ("category", "title", "place", "starts_at", "capacity"):
        body = listing_body()
        del body[field]
        assert error_code(as_author.post(API, json=body), 422) == "VALIDATION_ERROR", field


# --- Liste ve detay -------------------------------------------------------------------------------
def test_list_shows_upcoming_listings_soonest_first(as_author: TestClient, clock: Clock) -> None:
    late = create_listing(as_author, starts_at=later(48))
    soon = create_listing(as_author, starts_at=later(2))
    started = create_listing(as_author, starts_at=later(1))
    clock.at(3600)

    items = ok(as_author.get(API))["items"]

    assert [item["id"] for item in items] == [soon["id"], late["id"]]
    assert started["id"] not in {item["id"] for item in items}


def test_list_keeps_cancelled_listings_and_hides_removed_ones(
    as_author: TestClient, db: Session
) -> None:
    cancelled = create_listing(as_author, starts_at=later(1))
    removed = create_listing(as_author, starts_at=later(2))
    active = create_listing(as_author, starts_at=later(3))
    ok(as_author.post(f"{API}/{cancelled['id']}/cancel"))
    _remove(db, removed["id"])

    items = ok(as_author.get(API))["items"]

    assert [(item["id"], item["status"]) for item in items] == [
        (cancelled["id"], "cancelled"),
        (active["id"], "active"),
    ]


def test_list_filters_by_category(as_author: TestClient) -> None:
    create_listing(as_author, category="sport")
    game = create_listing(as_author, category="game")

    items = ok(as_author.get(API, params={"category": "game"}))["items"]

    assert [item["id"] for item in items] == [game["id"]]


def test_list_rejects_an_unknown_category(as_author: TestClient) -> None:
    assert error_code(as_author.get(API, params={"category": "book"}), 422) == "VALIDATION_ERROR"


def test_list_pages_with_a_cursor(as_author: TestClient) -> None:
    ids = [create_listing(as_author, starts_at=later(hours))["id"] for hours in (1, 1, 2)]

    first = ok(as_author.get(API, params={"limit": 2}))
    second = ok(as_author.get(API, params={"limit": 2, "cursor": first["next_cursor"]}))

    assert [item["id"] for item in first["items"] + second["items"]] == ids
    assert second["next_cursor"] is None


def test_list_rejects_a_broken_cursor(as_author: TestClient) -> None:
    assert error_code(as_author.get(API, params={"cursor": "bozuk"}), 400) == "INVALID_CURSOR"


def test_list_does_not_show_participant_names(as_author: TestClient, as_joiner: TestClient) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    item = ok(as_author.get(API))["items"][0]

    assert item["participant_count"] == 1
    assert item["participants"] is None


def test_list_marks_the_listings_the_user_joined(
    as_author: TestClient, as_joiner: TestClient
) -> None:
    joined = create_listing(as_author, starts_at=later(1))
    create_listing(as_author, starts_at=later(2))
    ok(as_joiner.post(f"{API}/{joined['id']}/join"))

    joiner_view = ok(as_joiner.get(API))["items"]
    author_view = ok(as_author.get(API))["items"]

    assert [item["is_participant"] for item in joiner_view] == [True, False]
    assert [item["is_participant"] for item in author_view] == [False, False]
    assert [item["can_manage"] for item in joiner_view] == [False, False]
    assert [item["can_manage"] for item in author_view] == [True, True]


def test_detail_of_a_missing_listing_is_404(as_author: TestClient) -> None:
    assert error_code(as_author.get(f"{API}/999999999"), 404) == "LISTING_NOT_FOUND"


def test_detail_of_a_started_listing_stays_open(as_author: TestClient, clock: Clock) -> None:
    listing = create_listing(as_author, starts_at=later(1))
    clock.at(7200)

    assert ok(as_author.get(f"{API}/{listing['id']}"))["id"] == listing["id"]


def test_detail_of_a_removed_listing_hides_its_text(
    as_author: TestClient, as_joiner: TestClient, db: Session
) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    _remove(db, listing["id"])

    shown = ok(as_joiner.get(f"{API}/{listing['id']}"))

    assert shown["is_removed"] is True
    assert (shown["title"], shown["description"], shown["place"]) == ("", "", "")
    assert shown["participants"] is None


def test_participant_names_are_shown_to_the_author_and_participants_only(
    as_author: TestClient, as_joiner: TestClient, as_other: TestClient, joiner: User
) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    expected = [{"id": joiner.id, "full_name": "Mert Katılan"}]

    assert ok(as_author.get(f"{API}/{listing['id']}"))["participants"] == expected
    assert ok(as_joiner.get(f"{API}/{listing['id']}"))["participants"] == expected
    stranger_view = ok(as_other.get(f"{API}/{listing['id']}"))
    assert stranger_view["participants"] is None
    assert stranger_view["participant_count"] == 1
    assert stranger_view["can_manage"] is False


# --- Düzenleme ------------------------------------------------------------------------------------
def test_author_edits_only_the_sent_fields(as_author: TestClient) -> None:
    listing = create_listing(as_author)

    edited = ok(
        as_author.patch(
            f"{API}/{listing['id']}",
            json={"title": "Sabah halı saha", "starts_at": later(30), "capacity": 5},
        )
    )

    assert edited["title"] == "Sabah halı saha"
    assert edited["starts_at"] == iso(T0 + timedelta(hours=30))
    assert edited["capacity"] == 5
    assert edited["place"] == listing["place"]
    assert edited["category"] == listing["category"]


@pytest.mark.parametrize(
    "body",
    [{}, {"title": "Akşam halı saha", "capacity": 2, "starts_at": later()}],
    ids=["empty", "same-values"],
)
def test_edit_without_changes_writes_nothing(
    as_author: TestClient, clock: Clock, body: dict
) -> None:
    """Değişmeyen ilan düzenlenmiş sayılmaz: #23 PR 2'de düzenleme yeni AI kontrolü başlatacak."""
    listing = create_listing(as_author)
    clock.at(60)

    edited = ok(as_author.patch(f"{API}/{listing['id']}", json=body))

    assert edited["updated_at"] == listing["updated_at"]


def test_author_changes_the_category(as_author: TestClient, clock: Clock) -> None:
    listing = create_listing(as_author, category="sport")
    clock.at(60)

    edited = ok(as_author.patch(f"{API}/{listing['id']}", json={"category": "game"}))

    assert edited["category"] == "game"
    assert edited["updated_at"] == iso(T0 + timedelta(seconds=60))
    games = ok(as_author.get(API, params={"category": "game"}))["items"]
    assert [item["id"] for item in games] == [listing["id"]]


def test_only_the_author_edits(as_author: TestClient, as_joiner: TestClient) -> None:
    listing = create_listing(as_author)

    response = as_joiner.patch(f"{API}/{listing['id']}", json={"title": "Benim"})

    assert error_code(response, 403) == "NOT_LISTING_OWNER"


def test_edit_of_a_missing_listing_is_404(as_author: TestClient) -> None:
    response = as_author.patch(f"{API}/999999999", json={"title": "Yok"})

    assert error_code(response, 404) == "LISTING_NOT_FOUND"


def test_edit_rejects_a_new_time_in_the_past(as_author: TestClient) -> None:
    listing = create_listing(as_author)

    response = as_author.patch(f"{API}/{listing['id']}", json={"starts_at": iso(T0)})

    assert error_code(response, 422) == "LISTING_IN_PAST"


@pytest.mark.parametrize(
    "body",
    [
        {"title": None},
        {"capacity": None},
        {"price": 5},
        {"capacity": 0},
        {"starts_at": OVERFLOW_HIGH},
        {"starts_at": OVERFLOW_LOW},
        {"starts_at": AFTER_MAX_YEAR},
    ],
    ids=[
        "null-title",
        "null-capacity",
        "price",
        "capacity-0",
        "overflow-high",
        "overflow-low",
        "after-2100",
    ],
)
def test_edit_rejects_invalid_input(as_author: TestClient, body: dict) -> None:
    listing = create_listing(as_author)

    response = as_author.patch(f"{API}/{listing['id']}", json=body)

    assert error_code(response, 422) == "VALIDATION_ERROR"


def test_capacity_cannot_go_below_the_participants(
    as_author: TestClient, as_joiner: TestClient, as_other: TestClient
) -> None:
    listing = create_listing(as_author, capacity=3)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    ok(as_other.post(f"{API}/{listing['id']}/join"))

    response = as_author.patch(f"{API}/{listing['id']}", json={"capacity": 1})

    assert error_code(response, 409) == "CAPACITY_BELOW_PARTICIPANTS"
    assert ok(as_author.patch(f"{API}/{listing['id']}", json={"capacity": 2}))["capacity"] == 2


def test_started_listing_cannot_be_edited(as_author: TestClient, clock: Clock) -> None:
    listing = create_listing(as_author, starts_at=later(1))
    clock.at(3600)

    response = as_author.patch(f"{API}/{listing['id']}", json={"title": "Geç"})

    assert error_code(response, 409) == "LISTING_STARTED"


def test_cancelled_listing_cannot_be_edited(as_author: TestClient) -> None:
    listing = create_listing(as_author)
    ok(as_author.post(f"{API}/{listing['id']}/cancel"))

    response = as_author.patch(f"{API}/{listing['id']}", json={"title": "Tekrar"})

    assert error_code(response, 409) == "LISTING_CANCELLED"


def test_removed_listing_cannot_be_edited(as_author: TestClient, db: Session) -> None:
    """ADR-0013 §6.5: kaldırılan içerik düzenlenemez; düzenleme yeni kontrol başlatmaz."""
    listing = create_listing(as_author)
    _remove(db, listing["id"])

    response = as_author.patch(f"{API}/{listing['id']}", json={"title": "Geri"})

    assert error_code(response, 409) == "ITEM_REMOVED"


# --- İptal ----------------------------------------------------------------------------------------
def test_author_cancels_and_the_listing_shows_as_cancelled(
    as_author: TestClient, as_joiner: TestClient
) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    cancelled = ok(as_author.post(f"{API}/{listing['id']}/cancel"))

    assert cancelled["status"] == "cancelled"
    assert cancelled["participant_count"] == 1
    assert ok(as_joiner.get(f"{API}/{listing['id']}"))["status"] == "cancelled"


def test_cancelling_twice_changes_nothing(as_author: TestClient) -> None:
    listing = create_listing(as_author)
    ok(as_author.post(f"{API}/{listing['id']}/cancel"))

    assert ok(as_author.post(f"{API}/{listing['id']}/cancel"))["status"] == "cancelled"


def test_only_the_author_cancels(as_author: TestClient, as_joiner: TestClient) -> None:
    listing = create_listing(as_author)

    response = as_joiner.post(f"{API}/{listing['id']}/cancel")

    assert error_code(response, 403) == "NOT_LISTING_OWNER"


def test_cancel_of_a_missing_listing_is_404(as_author: TestClient) -> None:
    assert error_code(as_author.post(f"{API}/999999999/cancel"), 404) == "LISTING_NOT_FOUND"


def test_started_listing_cannot_be_cancelled(as_author: TestClient, clock: Clock) -> None:
    listing = create_listing(as_author, starts_at=later(1))
    clock.at(3600)

    response = as_author.post(f"{API}/{listing['id']}/cancel")

    assert error_code(response, 409) == "LISTING_STARTED"


def test_removed_listing_cannot_be_cancelled(as_author: TestClient, db: Session) -> None:
    listing = create_listing(as_author)
    _remove(db, listing["id"])

    response = as_author.post(f"{API}/{listing['id']}/cancel")

    assert error_code(response, 409) == "ITEM_REMOVED"
