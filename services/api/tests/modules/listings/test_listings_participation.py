"""T-07.1 (#23): ilana katılma, ayrılma ve kapasite (FR-29, MT-US11-01).

İlanı açan kişi kapasiteye dahil değildir ve kendi ilanına katılamaz. Eşzamanlı istekler
`test_listings_race.py`'dedir.
"""

from fastapi.testclient import TestClient
from listings_testdata import API, T0, Clock, create_listing, error_code, later, ok
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.listings.models import Listing, ListingParticipant
from app.modules.users.public import User


def _rows(db: Session, listing_id: int) -> int:
    return db.scalar(
        select(func.count())
        .select_from(ListingParticipant)
        .where(ListingParticipant.listing_id == listing_id)
    )


# --- Katılma --------------------------------------------------------------------------------------
def test_join_adds_the_user_and_counts_them(
    as_author: TestClient, as_joiner: TestClient, joiner: User, db: Session
) -> None:
    listing = create_listing(as_author)

    joined = ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    assert joined["participant_count"] == 1
    assert joined["is_participant"] is True
    assert joined["participants"] == [{"id": joiner.id, "full_name": "Mert Katılan"}]
    assert _rows(db, listing["id"]) == 1


def test_joining_twice_changes_nothing(
    as_author: TestClient, as_joiner: TestClient, db: Session
) -> None:
    listing = create_listing(as_author, capacity=1)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    again = ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    assert again["participant_count"] == 1
    assert _rows(db, listing["id"]) == 1


def test_full_listing_rejects_a_new_participant(
    as_author: TestClient, as_joiner: TestClient, as_other: TestClient, db: Session
) -> None:
    """MT-US11-01: kapasite 1 olan ilana ikinci kişi katılamaz."""
    listing = create_listing(as_author, capacity=1)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    response = as_other.post(f"{API}/{listing['id']}/join")

    assert error_code(response, 409) == "LISTING_FULL"
    assert _rows(db, listing["id"]) == 1


def test_author_cannot_join_their_own_listing(as_author: TestClient, db: Session) -> None:
    listing = create_listing(as_author)

    response = as_author.post(f"{API}/{listing['id']}/join")

    assert error_code(response, 409) == "CANNOT_JOIN_OWN_LISTING"
    assert _rows(db, listing["id"]) == 0


def test_join_of_a_missing_listing_is_404(as_joiner: TestClient) -> None:
    assert error_code(as_joiner.post(f"{API}/999999999/join"), 404) == "LISTING_NOT_FOUND"


def test_cancelled_listing_cannot_be_joined(as_author: TestClient, as_joiner: TestClient) -> None:
    listing = create_listing(as_author)
    ok(as_author.post(f"{API}/{listing['id']}/cancel"))

    response = as_joiner.post(f"{API}/{listing['id']}/join")

    assert error_code(response, 409) == "LISTING_CANCELLED"


def test_started_listing_cannot_be_joined(
    as_author: TestClient, as_joiner: TestClient, clock: Clock
) -> None:
    listing = create_listing(as_author, starts_at=later(1))
    clock.at(3600)

    response = as_joiner.post(f"{API}/{listing['id']}/join")

    assert error_code(response, 409) == "LISTING_STARTED"


def test_removed_listing_cannot_be_joined(
    as_author: TestClient, as_joiner: TestClient, db: Session
) -> None:
    listing = create_listing(as_author)
    db.execute(update(Listing).where(Listing.id == listing["id"]).values(removed_at=T0))
    db.commit()

    response = as_joiner.post(f"{API}/{listing['id']}/join")

    assert error_code(response, 409) == "ITEM_REMOVED"


def test_a_freed_seat_can_be_taken(
    as_author: TestClient, as_joiner: TestClient, as_other: TestClient
) -> None:
    listing = create_listing(as_author, capacity=1)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    ok(as_joiner.post(f"{API}/{listing['id']}/leave"))

    assert ok(as_other.post(f"{API}/{listing['id']}/join"))["participant_count"] == 1


def test_raised_capacity_lets_one_more_join(
    as_author: TestClient, as_joiner: TestClient, as_other: TestClient
) -> None:
    listing = create_listing(as_author, capacity=1)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    ok(as_author.patch(f"{API}/{listing['id']}", json={"capacity": 2}))

    assert ok(as_other.post(f"{API}/{listing['id']}/join"))["participant_count"] == 2


# --- Ayrılma --------------------------------------------------------------------------------------
def test_leave_removes_the_user_and_the_count(
    as_author: TestClient, as_joiner: TestClient, db: Session
) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    left = ok(as_joiner.post(f"{API}/{listing['id']}/leave"))

    assert left["participant_count"] == 0
    assert left["is_participant"] is False
    assert left["participants"] is None
    assert _rows(db, listing["id"]) == 0


def test_leaving_without_joining_changes_nothing(
    as_author: TestClient, as_joiner: TestClient, as_other: TestClient
) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))

    left = ok(as_other.post(f"{API}/{listing['id']}/leave"))

    assert left["participant_count"] == 1


def test_leave_of_a_missing_listing_is_404(as_joiner: TestClient) -> None:
    assert error_code(as_joiner.post(f"{API}/999999999/leave"), 404) == "LISTING_NOT_FOUND"


def test_started_listing_cannot_be_left(
    as_author: TestClient, as_joiner: TestClient, clock: Clock
) -> None:
    listing = create_listing(as_author, starts_at=later(1))
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    clock.at(3600)

    response = as_joiner.post(f"{API}/{listing['id']}/leave")

    assert error_code(response, 409) == "LISTING_STARTED"


def test_cancelled_listing_can_be_left(as_author: TestClient, as_joiner: TestClient) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    ok(as_author.post(f"{API}/{listing['id']}/cancel"))

    assert ok(as_joiner.post(f"{API}/{listing['id']}/leave"))["participant_count"] == 0


def test_removed_listing_can_be_left(
    as_author: TestClient, as_joiner: TestClient, db: Session
) -> None:
    listing = create_listing(as_author)
    ok(as_joiner.post(f"{API}/{listing['id']}/join"))
    db.execute(update(Listing).where(Listing.id == listing["id"]).values(removed_at=T0))
    db.commit()

    left = ok(as_joiner.post(f"{API}/{listing['id']}/leave"))

    assert left["participant_count"] == 0
    assert _rows(db, listing["id"]) == 0
