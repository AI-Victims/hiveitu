"""T-08.1 (#26): Ayazağa kampüs lokasyonları, idempotent seed ve okuma uçları (FR-31, FR-45)."""

import pymysql
import pytest
from events_testdata import LOCATIONS_API, error_code, ids
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.locations import service as location_service
from app.modules.locations.models import CampusLocation
from app.modules.locations.public import (
    create_location,
    get_location,
    remove_location,
    seed_campus_locations,
    update_location,
)
from app.modules.locations.seed import AYAZAGA_LOCATIONS


def _count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(CampusLocation))


# ---------------------------------------------------------------------------
# Seed
# ---------------------------------------------------------------------------
def test_seed_list_has_15_to_25_unique_ayazaga_locations() -> None:
    codes = [item.code for item in AYAZAGA_LOCATIONS]
    assert 15 <= len(codes) <= 25
    assert len(set(codes)) == len(codes)
    assert len({item.name for item in AYAZAGA_LOCATIONS}) == len(codes)
    for item in AYAZAGA_LOCATIONS:
        # Ayazağa yerleşkesinin sınırları içinde; yarıçap geniş ama makul (ADR-0010 §1).
        assert 41.098 <= item.latitude <= 41.113, item.code
        assert 29.012 <= item.longitude <= 29.040, item.code
        assert 30 <= item.checkin_radius_m <= 150, item.code


def test_migration_already_seeded_the_campus(db: Session) -> None:
    stored = set(db.scalars(select(CampusLocation.code)))
    assert {item.code for item in AYAZAGA_LOCATIONS} <= stored
    assert seed_campus_locations(db) == 0


def test_seed_is_idempotent_and_does_not_touch_edited_rows(db: Session) -> None:
    db.execute(delete(CampusLocation))
    assert _count(db) == 0

    assert seed_campus_locations(db) == len(AYAZAGA_LOCATIONS)
    assert _count(db) == len(AYAZAGA_LOCATIONS)

    # Yönetici yarıçapı değiştirdi; seed tekrar çalışınca bunu ezmez ve yeni satır eklemez.
    first = AYAZAGA_LOCATIONS[0]
    row = db.scalar(select(CampusLocation).where(CampusLocation.code == first.code))
    update_location(db, row.id, checkin_radius_m=145)
    assert seed_campus_locations(db) == 0
    assert _count(db) == len(AYAZAGA_LOCATIONS)
    db.refresh(row)
    assert row.checkin_radius_m == 145

    # Silinen tek bir nokta geri eklenir.
    db.delete(row)
    db.flush()
    assert seed_campus_locations(db) == 1
    assert _count(db) == len(AYAZAGA_LOCATIONS)


# ---------------------------------------------------------------------------
# Okuma uçları
# ---------------------------------------------------------------------------
def test_list_requires_login(client: TestClient, db: Session) -> None:
    response = client.get(LOCATIONS_API)
    assert response.status_code == 401
    assert error_code(response) == "UNAUTHORIZED"


def test_student_lists_locations_with_coordinates_and_radius(
    as_student: TestClient, places: dict[str, int]
) -> None:
    response = as_student.get(LOCATIONS_API, params={"limit": 100})
    assert response.status_code == 200
    body = response.json()
    by_id = {item["id"]: item for item in body["items"]}
    library = by_id[places["kutuphane"]]
    assert library == {
        "id": places["kutuphane"],
        "code": "test-kutuphane",
        "name": "Test Kütüphanesi",
        "category": "library",
        "latitude": 41.103665,
        "longitude": 29.021151,
        "checkin_radius_m": 60,
    }


def test_list_is_paginated_with_a_cursor(as_student: TestClient, places: dict[str, int]) -> None:
    seen: list[int] = []
    cursor = None
    while True:
        params = {"limit": 5} | ({"cursor": cursor} if cursor else {})
        response = as_student.get(LOCATIONS_API, params=params)
        assert response.status_code == 200
        page = response.json()
        assert len(page["items"]) <= 5
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == len(set(seen))
    assert {places["kutuphane"], places["stadyum"]} <= set(seen)


def test_removed_location_is_hidden(
    db: Session, as_student: TestClient, places: dict[str, int]
) -> None:
    remove_location(db, places["stadyum"])
    db.commit()

    listed = as_student.get(LOCATIONS_API, params={"limit": 100})
    assert places["stadyum"] not in ids(listed)
    assert places["kutuphane"] in ids(listed)

    detail = as_student.get(f"{LOCATIONS_API}/{places['stadyum']}")
    assert detail.status_code == 404
    assert error_code(detail) == "LOCATION_NOT_FOUND"
    assert get_location(db, places["stadyum"]) is None


def test_detail(as_student: TestClient, places: dict[str, int]) -> None:
    response = as_student.get(f"{LOCATIONS_API}/{places['kutuphane']}")
    assert response.status_code == 200
    assert response.json()["name"] == "Test Kütüphanesi"


def test_detail_of_unknown_location_is_404(as_student: TestClient, db: Session) -> None:
    response = as_student.get(f"{LOCATIONS_API}/999999999")
    assert response.status_code == 404
    assert error_code(response) == "LOCATION_NOT_FOUND"


def test_update_location_changes_only_given_fields(db: Session, places: dict[str, int]) -> None:
    update_location(db, places["kutuphane"], name="Mustafa İnan", checkin_radius_m=80)
    info = get_location(db, places["kutuphane"])
    assert (info.name, info.checkin_radius_m, info.category) == ("Mustafa İnan", 80, "library")


def test_update_location_changes_category_and_coordinates(
    db: Session, places: dict[str, int]
) -> None:
    update_location(db, places["stadyum"], category="social", latitude=41.1, longitude=29.03)
    info = get_location(db, places["stadyum"])
    assert (info.category, info.latitude, info.longitude) == ("social", 41.1, 29.03)
    assert (info.name, info.checkin_radius_m) == ("Test Stadyumu", 120)


def test_removed_location_cannot_be_updated_or_removed_again(
    db: Session, places: dict[str, int]
) -> None:
    remove_location(db, places["stadyum"])
    with pytest.raises(NotFoundError) as edit:
        update_location(db, places["stadyum"], name="Yeni")
    assert edit.value.code == "LOCATION_NOT_FOUND"
    with pytest.raises(NotFoundError) as again:
        remove_location(db, places["stadyum"])
    assert again.value.code == "LOCATION_NOT_FOUND"


def test_duplicate_code_is_a_409(db: Session, places: dict[str, int]) -> None:
    with pytest.raises(ConflictError) as exc:
        create_location(
            db,
            code="test-kutuphane",
            name="Başka Kütüphane",
            category="library",
            latitude=41.1,
            longitude=29.02,
            checkin_radius_m=50,
        )
    assert exc.value.code == "LOCATION_CODE_TAKEN"


def test_seed_does_not_bring_back_a_removed_location(db: Session) -> None:
    first = AYAZAGA_LOCATIONS[0]
    row = db.scalar(select(CampusLocation).where(CampusLocation.code == first.code))
    remove_location(db, row.id)

    assert seed_campus_locations(db) == 0
    assert get_location(db, row.id) is None


def _new_location(db: Session, code: str) -> None:
    create_location(
        db,
        code=code,
        name="Yarış Noktası",
        category="social",
        latitude=41.1,
        longitude=29.02,
        checkin_radius_m=50,
    )


def test_concurrent_duplicate_code_is_a_409(
    db: Session, places: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ön kontrolü geçen eşzamanlı istek unique ihlaline (1062) çarpar: yine 409."""
    monkeypatch.setattr(location_service, "_code_in_use", lambda *_: False)
    with pytest.raises(ConflictError) as exc:
        _new_location(db, "test-kutuphane")
    assert exc.value.code == "LOCATION_CODE_TAKEN"
    assert get_location(db, places["kutuphane"]).name == "Test Kütüphanesi"


def test_integrity_error_other_than_a_duplicate_is_not_a_409(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_flush(*_args, **_kwargs):
        raise IntegrityError("INSERT", {}, pymysql.err.IntegrityError(1452, "foreign key"))

    monkeypatch.setattr(db, "flush", broken_flush)
    with pytest.raises(IntegrityError):
        _new_location(db, "test-yeni")
