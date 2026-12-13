"""Kampüs lokasyonları: okuma, idempotent seed ve #34'ün yönetici işlemleri (FR-45)."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate

from .models import CampusLocation, LocationCategory
from .schemas import LocationOut
from .seed import AYAZAGA_LOCATIONS

LOCATION_NOT_FOUND = "LOCATION_NOT_FOUND"
_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _coordinate(value: float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.000001"))


def _active() -> ColumnElement[bool]:
    return CampusLocation.removed_at.is_(None)


def not_found() -> NotFoundError:
    return NotFoundError(LOCATION_NOT_FOUND, "Kampüs lokasyonu bulunamadı.")


def _code_in_use(db: Session, code: str) -> bool:
    return bool(db.scalar(select(exists().where(CampusLocation.code == code))))


def _code_taken() -> ConflictError:
    return ConflictError("LOCATION_CODE_TAKEN", "Bu kısa adla bir kampüs lokasyonu zaten var.")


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
    """Yeni nokta ekler (flush). Aynı `code` (kaldırılmış olsa da): 409 `LOCATION_CODE_TAKEN`."""
    if _code_in_use(db, code):
        raise _code_taken()
    row = CampusLocation(
        code=code,
        name=name,
        category=LocationCategory(category).value,
        latitude=_coordinate(latitude),
        longitude=_coordinate(longitude),
        checkin_radius_m=checkin_radius_m,
    )
    try:
        # Satır savepoint içinde eklenir: çakışmada geri alınır, oturum kullanılabilir kalır.
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError as exc:
        # Yalnızca yinelenen anahtar eşzamanlı aynı kısa addır; diğer bütünlük hataları
        # bir hatadır ve 500 olarak görünmeli (ADR-0014 §2.3).
        if getattr(exc.orig, "args", (None,))[0] != _MYSQL_DUPLICATE_ENTRY:
            raise
        raise _code_taken() from exc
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
