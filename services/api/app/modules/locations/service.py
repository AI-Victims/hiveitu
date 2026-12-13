"""Kampüs lokasyonları: okuma, idempotent seed ve #34'ün yönetici işlemleri (FR-45)."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate

from .models import CampusLocation, LocationCategory
from .schemas import LocationOut
from .seed import AYAZAGA_LOCATIONS

LOCATION_NOT_FOUND = "LOCATION_NOT_FOUND"


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _coordinate(value: float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.000001"))


def _active() -> object:
    return CampusLocation.removed_at.is_(None)


def not_found() -> NotFoundError:
    return NotFoundError(LOCATION_NOT_FOUND, "Kampüs lokasyonu bulunamadı.")


def list_locations(db: Session, params: CursorParams) -> CursorPage[LocationOut]:
    stmt = select(CampusLocation).where(_active())
    page = paginate(db, stmt, params, order_by=(CampusLocation.id,), descending=False)
    return CursorPage(
        items=[LocationOut.model_validate(row) for row in page.items],
        next_cursor=page.next_cursor,
    )


def get_location(db: Session, location_id: int) -> LocationOut | None:
    """Kaldırılmamış lokasyon; yoksa veya kaldırılmışsa `None`."""
    row = db.scalar(select(CampusLocation).where(CampusLocation.id == location_id, _active()))
    return None if row is None else LocationOut.model_validate(row)


def require_location(db: Session, location_id: int) -> LocationOut:
    location = get_location(db, location_id)
    if location is None:
        raise not_found()
    return location


def seed_campus_locations(db: Session) -> int:
    """Seed listesindeki eksik `code`'ları ekler; var olanlara (düzenlenmiş olsa da) dokunmaz.

    Eklenen satır sayısını döner. Commit çağırana aittir.
    """
    existing = set(db.scalars(select(CampusLocation.code)))
    missing = [item for item in AYAZAGA_LOCATIONS if item.code not in existing]
    for item in missing:
        db.add(
            CampusLocation(
                code=item.code,
                name=item.name,
                category=item.category.value,
                latitude=_coordinate(item.latitude),
                longitude=_coordinate(item.longitude),
                checkin_radius_m=item.checkin_radius_m,
            )
        )
    db.flush()
    return len(missing)


def create_location(
    db: Session,
    *,
    code: str,
    name: str,
    category: LocationCategory | str,
    latitude: float,
    longitude: float,
    checkin_radius_m: int,
) -> LocationOut:
    row = CampusLocation(
        code=code,
        name=name,
        category=LocationCategory(category).value,
        latitude=_coordinate(latitude),
        longitude=_coordinate(longitude),
        checkin_radius_m=checkin_radius_m,
    )
    db.add(row)
    db.flush()
    return LocationOut.model_validate(row)


def update_location(
    db: Session,
    location_id: int,
    *,
    name: str | None = None,
    category: LocationCategory | str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    checkin_radius_m: int | None = None,
) -> LocationOut:
    """Yalnızca verilen alanları değiştirir. Kaldırılmış lokasyon için `LOCATION_NOT_FOUND`."""
    row = db.scalar(select(CampusLocation).where(CampusLocation.id == location_id, _active()))
    if row is None:
        raise not_found()
    if name is not None:
        row.name = name
    if category is not None:
        row.category = LocationCategory(category).value
    if latitude is not None:
        row.latitude = _coordinate(latitude)
    if longitude is not None:
        row.longitude = _coordinate(longitude)
    if checkin_radius_m is not None:
        row.checkin_radius_m = checkin_radius_m
    db.flush()
    return LocationOut.model_validate(row)


def remove_location(db: Session, location_id: int) -> None:
    """Lokasyonu kaldırıldı olarak işaretler. Yaklaşan etkinlik kontrolü çağıranın işidir
    (`events.public.location_has_upcoming_events`, FR-45)."""
    row = db.scalar(select(CampusLocation).where(CampusLocation.id == location_id, _active()))
    if row is None:
        raise not_found()
    row.removed_at = _utcnow()
    db.flush()
