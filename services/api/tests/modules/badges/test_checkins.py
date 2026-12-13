"""Check-in ve rozetler (T-09.1, #29; FR-33, FR-34, NFR-10; ADR-0010 §3)."""

import logging
from datetime import datetime, timedelta

import pymysql
import pytest
from badges_testdata import (
    BADGES_API,
    CHECKINS_API,
    NOW,
    ClientFor,
    MakePlace,
    body,
    north_of,
)
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.auth.public import CurrentUser
from app.modules.badges import service
from app.modules.badges.models import BadgeProgress, CheckIn, UserBadge
from app.modules.badges.public import list_user_badges
from app.modules.badges.schemas import CheckInIn
from app.modules.locations.public import LocationOut, remove_location
from app.modules.notifications.models import Notification
from app.modules.users.public import User

ACTIVITY_THRESHOLDS = [1, 5, 10, 23]


def _at(place: LocationOut, metres_north: float = 0) -> dict:
    return body(place.id, north_of(place.latitude, metres_north), place.longitude)


def _check_in(api: TestClient, place: LocationOut, metres_north: float = 0, **extra: object):
    return api.post(CHECKINS_API, json={**_at(place, metres_north), **extra})


def _count(db: Session, model: type, user: User) -> int:
    return db.scalar(select(func.count()).select_from(model).where(model.user_id == user.id))


def _badges(db: Session, user: User) -> list[tuple[str, int]]:
    return sorted(
        db.execute(select(UserBadge.kind, UserBadge.ref).where(UserBadge.user_id == user.id)).all()
    )


def _notifications(db: Session, user: User) -> list[tuple[str, str, int, str | None]]:
    return list(
        db.execute(
            select(
                Notification.event_type,
                Notification.target_type,
                Notification.target_id,
                Notification.target_title,
            )
            .where(Notification.user_id == user.id)
            .order_by(Notification.id)
        )
    )


# ---------------------------------------------------------------------------
# Yarıçap (FR-33, UC-13 E1)
# ---------------------------------------------------------------------------
def test_check_in_inside_the_radius_earns_the_location_and_first_activity_badge(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    library = places["kutuphane"]

    response = _check_in(client_for(student), library, metres_north=30, accuracy_m=12)

    assert response.status_code == 201, response.text
    data = response.json()
    assert data["location_id"] == library.id
    assert data["is_repeat"] is False
    assert data["checked_in_at"] == "2027-03-10T12:00:00Z"
    assert [
        (b["kind"], b["location_id"], b["threshold"], b["name"], b["category"])
        for b in data["new_badges"]
    ] == [
        ("location", library.id, None, library.name, "library"),
        ("activity", None, 1, "İlk Adım", None),
    ]
    assert all(b["earned_at"] == "2027-03-10T12:00:00Z" for b in data["new_badges"])
    assert _count(db, CheckIn, student) == 1
    assert _badges(db, student) == [("activity", 1), ("location", library.id)]
    assert db.get(BadgeProgress, student.id).visited_count == 1


def test_check_in_exactly_on_the_radius_is_accepted(
    client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    library = places["kutuphane"]
    assert _check_in(client_for(student), library, metres_north=59.9).status_code == 201


def test_check_in_outside_the_radius_is_422_with_the_distance(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    library = places["kutuphane"]

    response = _check_in(client_for(student), library, metres_north=203)

    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "OUTSIDE_CHECKIN_RADIUS"
    assert error["details"] == {"distance_m": 210, "checkin_radius_m": 60}
    assert "210 m" in error["message"] and "60 m" in error["message"]
    assert _count(db, CheckIn, student) == 0
    assert _badges(db, student) == []
    assert db.get(BadgeProgress, student.id) is None


def test_just_outside_the_radius_is_refused(
    client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    response = _check_in(client_for(student), places["kutuphane"], metres_north=60.5)
    assert response.status_code == 422
    assert response.json()["error"]["details"]["distance_m"] == 70


def test_each_location_uses_its_own_radius(
    client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    api = client_for(student)
    assert _check_in(api, places["kutuphane"], metres_north=100).status_code == 422
    assert _check_in(api, places["stadyum"], metres_north=100).status_code == 201


# ---------------------------------------------------------------------------
# Lokasyon
# ---------------------------------------------------------------------------
def test_unknown_location_is_404(client_for: ClientFor, student: User) -> None:
    response = client_for(student).post(CHECKINS_API, json=body(999_999_999, 41.1, 29.02))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "LOCATION_NOT_FOUND"


def test_removed_location_is_404(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    remove_location(db, places["kutuphane"].id)
    db.commit()

    response = _check_in(client_for(student), places["kutuphane"])

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "LOCATION_NOT_FOUND"


# ---------------------------------------------------------------------------
# Tekrar check-in (ADR-0010 §3.4)
# ---------------------------------------------------------------------------
def test_repeat_on_the_same_day_is_accepted_without_a_new_row_or_badge(
    db: Session,
    client_for: ClientFor,
    clock_at,
    student: User,
    places: dict[str, LocationOut],
) -> None:
    api = client_for(student)
    _check_in(api, places["kutuphane"])
    clock_at(NOW + timedelta(hours=2))

    response = _check_in(api, places["kutuphane"], metres_north=10)

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["is_repeat"] is True
    assert data["new_badges"] == []
    assert data["checked_in_at"] == "2027-03-10T12:00:00Z"
    assert _count(db, CheckIn, student) == 1
    assert db.get(BadgeProgress, student.id).visited_count == 1


def test_repeat_on_another_day_is_stored_but_earns_nothing(
    db: Session,
    client_for: ClientFor,
    clock_at,
    student: User,
    places: dict[str, LocationOut],
) -> None:
    api = client_for(student)
    _check_in(api, places["kutuphane"])
    clock_at(NOW + timedelta(days=1))

    response = _check_in(api, places["kutuphane"])

    assert response.status_code == 201
    assert response.json()["is_repeat"] is False
    assert response.json()["new_badges"] == []
    assert _count(db, CheckIn, student) == 2
    assert _badges(db, student) == [("activity", 1), ("location", places["kutuphane"].id)]
    assert db.get(BadgeProgress, student.id).visited_count == 1


def test_the_day_follows_istanbul_time(
    db: Session,
    client_for: ClientFor,
    clock_at,
    student: User,
    places: dict[str, LocationOut],
) -> None:
    """İstanbul UTC+3: 20:59 UTC aynı gün, 21:00 UTC (İstanbul'da gece yarısı) ertesi gün."""
    api = client_for(student)
    clock_at(datetime(2027, 3, 10, 0, 30))  # İstanbul 03:30
    _check_in(api, places["kutuphane"])

    clock_at(datetime(2027, 3, 10, 20, 59))  # İstanbul 23:59, aynı gün
    assert _check_in(api, places["kutuphane"]).status_code == 200

    clock_at(datetime(2027, 3, 10, 21, 0))  # İstanbul 00:00, ertesi gün
    assert _check_in(api, places["kutuphane"]).status_code == 201
    assert sorted(
        db.scalars(select(CheckIn.checked_in_on).where(CheckIn.user_id == student.id))
    ) == [
        datetime(2027, 3, 10).date(),
        datetime(2027, 3, 11).date(),
    ]


# ---------------------------------------------------------------------------
# Aktivite rozetleri: farklı lokasyon sayısı (FR-34, ADR-0010 §3.4)
# ---------------------------------------------------------------------------
def test_activity_badges_at_1_5_10_and_23_distinct_locations(
    db: Session, client_for: ClientFor, student: User, make_place: MakePlace
) -> None:
    api = client_for(student)
    earned_at: dict[int, int] = {}

    for visit in range(1, 24):
        response = _check_in(api, make_place())
        assert response.status_code == 201, response.text
        for badge in response.json()["new_badges"]:
            if badge["kind"] == "activity":
                earned_at[badge["threshold"]] = visit

    assert earned_at == {1: 1, 5: 5, 10: 10, 23: 23}
    assert db.get(BadgeProgress, student.id).visited_count == 23
    assert [ref for kind, ref in _badges(db, student) if kind == "activity"] == ACTIVITY_THRESHOLDS


def test_badges_of_one_user_do_not_count_for_another(
    db: Session,
    client_for: ClientFor,
    student: User,
    other: User,
    places: dict[str, LocationOut],
) -> None:
    _check_in(client_for(student), places["kutuphane"])

    response = _check_in(client_for(other), places["kutuphane"])

    assert [b["kind"] for b in response.json()["new_badges"]] == ["location", "activity"]
    assert db.get(BadgeProgress, other.id).visited_count == 1


# ---------------------------------------------------------------------------
# Bildirim (FR-36 g): commit'ten sonra, kazanılan her rozet için bir tane
# ---------------------------------------------------------------------------
def test_each_new_badge_sends_one_notification(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    library = places["kutuphane"]
    api = client_for(student)
    _check_in(api, library)
    _check_in(api, library)  # tekrar: bildirim yok

    ids = dict(
        db.execute(
            select(UserBadge.kind, UserBadge.id).where(UserBadge.user_id == student.id)
        ).all()
    )
    assert _notifications(db, student) == [
        ("badge_earned", "badge", ids["location"], library.name),
        ("badge_earned", "badge", ids["activity"], "İlk Adım"),
    ]


def test_refused_check_in_sends_no_notification(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    _check_in(client_for(student), places["kutuphane"], metres_north=500)
    assert _notifications(db, student) == []


# ---------------------------------------------------------------------------
# Gizlilik (NFR-10, ADR-0010 §3.2–3.3)
# ---------------------------------------------------------------------------
def test_badge_tables_have_no_position_columns(db: Session) -> None:
    columns = {
        table: {column["name"] for column in inspect(db.connection()).get_columns(table)}
        for table in ("badges_checkins", "badges_user_badges", "badges_progress")
    }
    assert columns["badges_checkins"] == {
        "id",
        "user_id",
        "location_id",
        "checked_in_on",
        "created_at",
        "is_demo",
    }
    for names in columns.values():
        assert not {n for n in names if "lat" in n or "lon" in n or "accuracy" in n}, names


def test_position_is_not_logged(
    caplog: pytest.LogCaptureFixture,
    client_for: ClientFor,
    student: User,
    places: dict[str, LocationOut],
) -> None:
    caplog.set_level(logging.DEBUG)
    api = client_for(student)
    _check_in(api, places["kutuphane"], metres_north=7.77, accuracy_m=13.37)
    _check_in(api, places["kutuphane"], metres_north=777)

    for value in (repr(north_of(places["kutuphane"].latitude, 7.77)), "13.37", "29.021151"):
        assert value not in caplog.text


def test_check_ins_are_not_demo(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    """Demo modu #190'da; şimdilik her check-in gerçek konumla ve `is_demo = false`."""
    _check_in(client_for(student), places["kutuphane"], accuracy_m=25)
    assert db.scalars(select(CheckIn.is_demo).where(CheckIn.user_id == student.id)).all() == [False]


# ---------------------------------------------------------------------------
# Yetki ve doğrulama
# ---------------------------------------------------------------------------
def test_check_in_requires_login(client: TestClient, db: Session) -> None:
    assert client.post(CHECKINS_API, json=body(1, 41.1, 29.02)).status_code == 401


def test_badges_require_login(client: TestClient, db: Session) -> None:
    assert client.get(BADGES_API).status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"latitude": 41.1, "longitude": 29.02},
        {"location_id": 1, "longitude": 29.02},
        {"location_id": 1, "latitude": 41.1},
        body(1, 90.01, 29.02),
        body(1, -90.01, 29.02),
        body(1, 41.1, 180.01),
        body(1, 41.1, -180.01),
        body(1, 41.1, 29.02, accuracy_m=-1),
        body(0, 41.1, 29.02),
        body(1, "kuzey", 29.02),
    ],
)
def test_invalid_check_in_is_422(
    db: Session, client_for: ClientFor, student: User, payload: dict
) -> None:
    response = client_for(student).post(CHECKINS_API, json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# Koleksiyon (GET /badges)
# ---------------------------------------------------------------------------
def test_collection_lists_locations_and_activity_badges_with_progress(
    db: Session,
    client_for: ClientFor,
    student: User,
    places: dict[str, LocationOut],
) -> None:
    library, stadium = places["kutuphane"], places["stadyum"]
    api = client_for(student)
    _check_in(api, library)

    data = api.get(BADGES_API).json()

    assert data["visited_count"] == 1
    mine = {b["location_id"]: b for b in data["location_badges"]}
    assert mine[library.id]["earned_at"] == "2027-03-10T12:00:00Z"
    assert mine[library.id]["name"] == library.name
    assert mine[stadium.id]["earned_at"] is None
    assert (mine[library.id]["category"], mine[stadium.id]["category"]) == ("library", "sports")
    assert all(b["category"] is None for b in data["activity_badges"])
    assert [b["threshold"] for b in data["activity_badges"]] == ACTIVITY_THRESHOLDS
    assert [b["earned_at"] is not None for b in data["activity_badges"]] == [
        True,
        False,
        False,
        False,
    ]
    assert [b["name"] for b in data["activity_badges"]] == [
        "İlk Adım",
        "Kampüs Gezgini",
        "Kampüs Kâşifi",
        "Ayazağa Ustası",
    ]


def test_collection_keeps_an_earned_badge_of_a_removed_location(
    db: Session,
    client_for: ClientFor,
    student: User,
    places: dict[str, LocationOut],
) -> None:
    library, stadium = places["kutuphane"], places["stadyum"]
    api = client_for(student)
    _check_in(api, library)
    remove_location(db, library.id)
    remove_location(db, stadium.id)
    db.commit()

    ids = [b["location_id"] for b in api.get(BADGES_API).json()["location_badges"]]

    assert library.id in ids  # kazanılmış: kalır
    kept = next(
        b for b in api.get(BADGES_API).json()["location_badges"] if b["location_id"] == library.id
    )
    assert (kept["name"], kept["category"]) == (library.name, "library")
    assert stadium.id not in ids  # kazanılmamış ve kaldırılmış: listede yok


def test_collection_is_per_user(
    db: Session,
    client_for: ClientFor,
    student: User,
    other: User,
    places: dict[str, LocationOut],
) -> None:
    _check_in(client_for(student), places["kutuphane"])

    data = client_for(other).get(BADGES_API).json()

    assert data["visited_count"] == 0
    assert all(b["earned_at"] is None for b in data["location_badges"])
    assert all(b["earned_at"] is None for b in data["activity_badges"])


# ---------------------------------------------------------------------------
# Profil için public arayüz (#31, FR-38, FR-48)
# ---------------------------------------------------------------------------
def test_list_user_badges_can_hide_location_badges(
    db: Session, client_for: ClientFor, student: User, places: dict[str, LocationOut]
) -> None:
    _check_in(client_for(student), places["kutuphane"])

    every = list_user_badges(db, student.id, include_location_badges=True)
    hidden = list_user_badges(db, student.id, include_location_badges=False)

    assert [b.category for b in every] == ["library", None]
    assert [(b.kind, b.name) for b in every] == [
        ("location", places["kutuphane"].name),
        ("activity", "İlk Adım"),
    ]
    assert [(b.kind, b.name) for b in hidden] == [("activity", "İlk Adım")]
    assert list_user_badges(db, 999_999_999, include_location_badges=True) == []


def test_integrity_error_other_than_a_duplicate_is_raised(
    db: Session, student: User, places: dict[str, LocationOut], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Yalnızca unique tekrarı (1062) "zaten var" sayılır; başka bütünlük hatası 500 olur."""

    def broken_flush(*_args: object, **_kwargs: object) -> None:
        raise IntegrityError("INSERT", {}, pymysql.err.IntegrityError(1452, "foreign key"))

    monkeypatch.setattr(db, "flush", broken_flush)
    user = CurrentUser(
        id=student.id,
        email=student.email,
        full_name=student.full_name,
        roles=student.role_set,
        session_id=1,
    )
    library = places["kutuphane"]
    payload = CheckInIn(
        location_id=library.id, latitude=library.latitude, longitude=library.longitude
    )
    with pytest.raises(IntegrityError):
        service.check_in(db, user, payload)


@pytest.mark.parametrize("value", ["Infinity", "-Infinity", "NaN"])
def test_non_finite_accuracy_is_422(
    db: Session, client_for: ClientFor, student: User, value: str
) -> None:
    raw = f'{{"location_id": 1, "latitude": 41.1, "longitude": 29.02, "accuracy_m": {value}}}'
    response = client_for(student).post(
        CHECKINS_API, content=raw, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
