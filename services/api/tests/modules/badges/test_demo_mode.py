"""Demo modu (T-09.3, #190; FR-35, ADR-0010 §4).

Admin'in işaretlediği demo hesabı konum göndermeden check-in yapabilir: mesafe kontrolü atlanır,
check-in ve o check-in'le kazanılan rozetler `is_demo = true` ile kaydedilir (istatistik dışı).
Rozet, sayaç ve bildirim gerçek check-in'deki gibidir (MT-US13-05). Unique key değişmez: aynı gün
aynı noktadaki ikinci check-in, demo ya da gerçek, tekrardır.
"""

import pytest
from badges_testdata import BADGES_API, CHECKINS_API, ClientFor, MakePlace, MakeUser, body, north_of
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.badges.models import BadgeProgress, CheckIn, UserBadge
from app.modules.badges.public import list_user_badges
from app.modules.locations.public import LocationOut, remove_location
from app.modules.notifications.models import Notification
from app.modules.users.public import User, set_demo_account


@pytest.fixture
def demo(db: Session, make_user: MakeUser) -> User:
    user = make_user(name="Demo Hesabı")
    set_demo_account(db, user.id, True)
    return user


def _demo_check_in(api, place: LocationOut, **extra: object):
    return api.post(CHECKINS_API, json={"location_id": place.id, **extra})


def _rows(db: Session, model: type, user: User) -> list[bool]:
    return list(db.scalars(select(model.is_demo).where(model.user_id == user.id)))


def test_demo_account_checks_in_without_a_position(
    db: Session, client_for: ClientFor, demo: User, places: dict[str, LocationOut]
) -> None:
    library = places["kutuphane"]

    response = _demo_check_in(client_for(demo), library)

    assert response.status_code == 201, response.text
    data = response.json()
    assert (data["location_id"], data["is_repeat"], data["is_demo"]) == (library.id, False, True)
    assert [(b["kind"], b["is_demo"]) for b in data["new_badges"]] == [
        ("location", True),
        ("activity", True),
    ]
    assert _rows(db, CheckIn, demo) == [True]
    assert sorted(_rows(db, UserBadge, demo)) == [True, True]
    assert db.get(BadgeProgress, demo.id).visited_count == 1
    sent = db.scalar(
        select(func.count()).select_from(Notification).where(Notification.user_id == demo.id)
    )
    assert sent == 2


def test_account_without_the_flag_cannot_check_in_without_a_position(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    response = _demo_check_in(client_for(student), places["kutuphane"])

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "DEMO_MODE_FORBIDDEN"
    assert _rows(db, CheckIn, student) == []
    assert db.get(BadgeProgress, student.id) is None


def test_removing_the_flag_closes_demo_mode(
    db: Session, client_for: ClientFor, demo: User, places: dict[str, LocationOut]
) -> None:
    set_demo_account(db, demo.id, False)

    response = _demo_check_in(client_for(demo), places["kutuphane"])

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "DEMO_MODE_FORBIDDEN"


def test_demo_account_sending_a_position_is_checked_like_anyone(
    db: Session, client_for: ClientFor, demo: User, places: dict[str, LocationOut]
) -> None:
    library = places["kutuphane"]
    api = client_for(demo)

    far = api.post(
        CHECKINS_API, json=body(library.id, north_of(library.latitude, 777), library.longitude)
    )
    assert far.status_code == 422
    assert far.json()["error"]["code"] == "OUTSIDE_CHECKIN_RADIUS"

    near = api.post(CHECKINS_API, json=body(library.id, library.latitude, library.longitude))
    assert near.status_code == 201, near.text
    assert near.json()["is_demo"] is False
    assert all(b["is_demo"] is False for b in near.json()["new_badges"])
    assert _rows(db, CheckIn, demo) == [False]


def test_demo_check_in_needs_an_active_location(
    db: Session, client_for: ClientFor, demo: User, make_place: MakePlace
) -> None:
    place = make_place()
    remove_location(db, place.id)
    db.commit()
    api = client_for(demo)

    for location_id in (place.id, 2_000_000_000):
        response = api.post(CHECKINS_API, json={"location_id": location_id})
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "LOCATION_NOT_FOUND"
    assert _rows(db, CheckIn, demo) == []


def test_second_check_in_on_the_same_day_is_a_repeat_in_either_mode(
    db: Session, client_for: ClientFor, demo: User, places: dict[str, LocationOut]
) -> None:
    library = places["kutuphane"]
    api = client_for(demo)
    _demo_check_in(api, library)

    again = _demo_check_in(api, library)
    real = api.post(CHECKINS_API, json=body(library.id, library.latitude, library.longitude))

    for response in (again, real):
        assert response.status_code == 200, response.text
        assert response.json()["is_repeat"] is True
        assert response.json()["is_demo"] is True  # bugünkü (ilk) check-in demo
        assert response.json()["new_badges"] == []
    assert _rows(db, CheckIn, demo) == [True]


def test_demo_check_ins_reach_activity_thresholds(
    db: Session, client_for: ClientFor, demo: User, make_place: MakePlace
) -> None:
    api = client_for(demo)

    earned = [_demo_check_in(api, make_place()).json() for _ in range(5)]

    fifth = [(b["kind"], b["threshold"], b["is_demo"]) for b in earned[-1]["new_badges"]]
    assert fifth == [("location", None, True), ("activity", 5, True)]
    assert db.get(BadgeProgress, demo.id).visited_count == 5


def test_collection_shows_demo_mode_and_demo_badges(
    db: Session,
    client_for: ClientFor,
    demo: User,
    student: User,
    places: dict[str, LocationOut],
) -> None:
    library, stadium = places["kutuphane"], places["stadyum"]
    _demo_check_in(client_for(demo), library)

    data = client_for(demo).get(BADGES_API).json()

    assert data["demo_mode"] is True
    mine = {b["location_id"]: b["is_demo"] for b in data["location_badges"]}
    assert (mine[library.id], mine[stadium.id]) == (True, False)
    assert [b["is_demo"] for b in data["activity_badges"]] == [True, False, False, False]
    assert client_for(student).get(BADGES_API).json()["demo_mode"] is False


def test_listed_badges_say_whether_they_are_demo(
    db: Session, client_for: ClientFor, demo: User, places: dict[str, LocationOut]
) -> None:
    _demo_check_in(client_for(demo), places["kutuphane"])

    badges = list_user_badges(db, demo.id, include_location_badges=True)

    assert [(b.kind, b.is_demo) for b in badges] == [("location", True), ("activity", True)]


@pytest.mark.parametrize(
    "extra",
    [
        {"accuracy_m": 10},
        {"latitude": 41.1},
        {"longitude": 29.02},
        {"latitude": None, "longitude": 29.02},
    ],
)
def test_partial_position_is_422(
    db: Session, client_for: ClientFor, demo: User, places: dict[str, LocationOut], extra: dict
) -> None:
    response = _demo_check_in(client_for(demo), places["kutuphane"], **extra)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert _rows(db, CheckIn, demo) == []
