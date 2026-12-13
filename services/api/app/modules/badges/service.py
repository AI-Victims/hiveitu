"""Check-in ve rozetler (T-09.1, #29; FR-33, FR-34; ADR-0010 §3).

Akış (tek transaction):
1. Lokasyon `FOR SHARE` ile okunur: check-in sürerken kaldırılamaz (kaldırma `FOR UPDATE`).
2. Mesafe Haversine ile hesaplanır; yarıçap dışındaysa 422. Konum burada biter: veritabanına,
   loga ya da başka modüle gitmez (NFR-10).
3. Kullanıcının `badges_progress` satırı upsert + `FOR UPDATE` ile kilitlenir (ADR-0014 §2.4).
   Aynı kullanıcının check-in'leri buradan sonra sırayla çalışır.
4. Bugünkü check-in ve lokasyon rozeti önce eklenir, unique key tekrarı yakalar (`1062`). İstek
   kilitten önce kimlik doğrulamada bir okuma yaptığı için transaction'ın anlık görüntüsü eskidir;
   "var mı" sorusu düz okumayla değil eklemeyle sorulur. Olmayan satırı kilitli okumak da gap
   kilidi alır ve başka kullanıcıların eklemeleriyle deadlock'a yol açabilir.
5. Commit'ten sonra kazanılan her rozet için bildirim (FR-36 g, ADR-0009).

Demo modu (FR-35, ADR-0010 §4): konumsuz istek yalnızca admin'in işaretlediği demo hesabına
açıktır. 2. adım atlanır; check-in ve o check-in'le kazanılan rozetler `is_demo` ile kaydedilir,
istatistiklerde sayılmaz. Rozet, sayaç ve bildirim gerçek check-in'deki gibidir (MT-US13-05).
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ForbiddenError, NotFoundError
from app.modules.auth.public import CurrentUser
from app.modules.locations.public import (
    LOCATION_NOT_FOUND,
    CampusLocation,
    LocationCategory,
    get_location,
)
from app.modules.notifications.public import NotificationEvent, NotificationTarget, notify
from app.modules.users.public import is_demo_account

from . import clock
from .distance import distance_m, rounded_distance_m, within_radius
from .models import BadgeKind, BadgeProgress, CheckIn, UserBadge
from .schemas import BadgeCollectionOut, BadgeOut, CheckInIn, CheckInOut

_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali

# Türkiye 2016'dan beri yıl boyu UTC+3 (yaz saati yok). Sabit ofset, Windows'ta `tzdata`
# paketi gerektirmez.
_ISTANBUL = timezone(timedelta(hours=3))

# Aktivite rozetleri: check-in yapılan farklı lokasyon sayısı (FR-34, ADR-0010 §3.4). Eşikler
# sabittir; lokasyon eklenip kaldırılınca değişmez, kazanılan rozet geri alınmaz.
ACTIVITY_BADGES: tuple[tuple[int, str], ...] = (
    (1, "İlk Adım"),
    (5, "Kampüs Gezgini"),
    (10, "Kampüs Kâşifi"),
    (23, "Ayazağa Ustası"),
)
_ACTIVITY_NAMES = dict(ACTIVITY_BADGES)


def _utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=UTC)


def _istanbul_day(moment: datetime) -> date:
    return _utc(moment).astimezone(_ISTANBUL).date()


def _location_not_found() -> NotFoundError:
    return NotFoundError(LOCATION_NOT_FOUND, "Kampüs lokasyonu bulunamadı.")


def _outside(distance: float, radius_m: int) -> AppError:
    shown = rounded_distance_m(distance)
    return AppError(
        "OUTSIDE_CHECKIN_RADIUS",
        f"Bu noktaya yaklaşık {shown} m uzaktasınız. Check-in için en fazla {radius_m} m "
        "yakında olmalısınız.",
        details={"distance_m": shown, "checkin_radius_m": radius_m},
        status_code=422,
    )


def _demo_forbidden() -> ForbiddenError:
    return ForbiddenError(
        "DEMO_MODE_FORBIDDEN", "Konumsuz check-in yalnızca demo hesaplarına açıktır."
    )


def _inserted(db: Session, row: object) -> bool:
    """Satırı savepoint içinde ekler; unique tekrarında (`1062`) `False`. Diğer bütünlük
    hataları yükselir (ADR-0014 §2.3)."""
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError as exc:
        if getattr(exc.orig, "args", (None,))[0] != _MYSQL_DUPLICATE_ENTRY:
            raise
        return False
    return True


def _lock_progress(db: Session, user_id: int) -> BadgeProgress:
    """Kullanıcının sayaç satırı, yoksa oluşturularak, yazma kilidiyle."""
    db.execute(
        mysql_insert(BadgeProgress)
        .values(user_id=user_id, visited_count=0)
        .on_duplicate_key_update(visited_count=BadgeProgress.visited_count)
    )
    return db.scalars(
        select(BadgeProgress)
        .where(BadgeProgress.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


_Place = tuple[str, LocationCategory]  # (ad, kategori)


def _badge_out(badge: UserBadge, places: dict[int, _Place]) -> BadgeOut:
    if badge.kind == BadgeKind.LOCATION:
        name, category = places[badge.ref]
        return BadgeOut(
            kind=BadgeKind.LOCATION,
            name=name,
            location_id=badge.ref,
            category=category,
            threshold=None,
            earned_at=_utc(badge.earned_at),
            is_demo=badge.is_demo,
        )
    return BadgeOut(
        kind=BadgeKind.ACTIVITY,
        name=_ACTIVITY_NAMES[badge.ref],
        location_id=None,
        category=None,
        threshold=badge.ref,
        earned_at=_utc(badge.earned_at),
        is_demo=badge.is_demo,
    )


def check_in(db: Session, user: CurrentUser, payload: CheckInIn) -> CheckInOut:
    """Yarıçap içindeyse ya da demo hesabının konumsuz isteğiyse check-in yapar ve rozetleri
    verir (FR-33, FR-34, FR-35)."""
    demo = payload.is_demo
    if demo and not is_demo_account(db, user.id):
        db.rollback()
        raise _demo_forbidden()
    location = get_location(db, payload.location_id, for_share=True)
    if location is None:
        db.rollback()
        raise _location_not_found()
    if payload.latitude is not None and payload.longitude is not None:  # demo modunda konum yok
        distance = distance_m(
            payload.latitude, payload.longitude, location.latitude, location.longitude
        )
        if not within_radius(distance, location.checkin_radius_m):
            db.rollback()
            raise _outside(distance, location.checkin_radius_m)

    now = clock.utcnow()
    progress = _lock_progress(db, user.id)
    today = CheckIn(
        user_id=user.id,
        location_id=location.id,
        checked_in_on=_istanbul_day(now),
        created_at=now,
        is_demo=demo,
    )
    if not _inserted(db, today):
        # Bugün bu lokasyonda zaten check-in var (§3.4): kayıt yok, rozet ilerlemez. Satır var
        # olduğundan kilitli okuma yalnızca onu kilitler ve en güncel hâlini görür.
        first = db.scalars(
            select(CheckIn)
            .where(
                CheckIn.user_id == user.id,
                CheckIn.location_id == location.id,
                CheckIn.checked_in_on == today.checked_in_on,
            )
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        ).one()
        checked_in_at, first_is_demo = first.created_at, first.is_demo
        db.commit()
        return CheckInOut(
            location_id=location.id,
            checked_in_at=_utc(checked_in_at),
            is_repeat=True,
            new_badges=[],
            is_demo=first_is_demo,
        )

    new: list[UserBadge] = []
    first_visit = UserBadge(
        user_id=user.id, kind=BadgeKind.LOCATION, ref=location.id, earned_at=now, is_demo=demo
    )
    if _inserted(db, first_visit):
        new.append(first_visit)
        progress.visited_count += 1
        # Sayaç kilit altında birer artar: yalnızca tam ulaşılan eşik verilir.
        if progress.visited_count in _ACTIVITY_NAMES:
            activity = UserBadge(
                user_id=user.id,
                kind=BadgeKind.ACTIVITY,
                ref=progress.visited_count,
                earned_at=now,
                is_demo=demo,
            )
            if _inserted(db, activity):
                new.append(activity)
    db.commit()

    places = {location.id: (location.name, location.category)}
    out = CheckInOut(
        location_id=location.id,
        checked_in_at=_utc(now),
        is_repeat=False,
        new_badges=[_badge_out(badge, places) for badge in new],
        is_demo=demo,
    )
    for row, badge in zip(new, out.new_badges, strict=True):
        notify(
            db,
            user_id=user.id,
            event=NotificationEvent.BADGE_EARNED,
            target_type=NotificationTarget.BADGE,
            target_id=row.id,
            target_title=badge.name,
        )
    return out


def _earned(db: Session, user_id: int) -> list[UserBadge]:
    return list(db.scalars(select(UserBadge).where(UserBadge.user_id == user_id)))


def _places(db: Session, location_ids: Iterable[int], *, with_active: bool) -> dict[int, _Place]:
    """Noktaların adı ve kategorisi, `id` sırasıyla. `with_active`: kaldırılmamış bütün noktalar
    da. Kaldırılmış nokta silinmediği için kazanılmış rozetinin adı ve kategorisi okunur."""
    ids = list(location_ids)
    if not ids and not with_active:
        return {}
    condition = CampusLocation.id.in_(ids)
    if with_active:
        condition = or_(CampusLocation.removed_at.is_(None), condition)
    rows = db.execute(
        select(CampusLocation.id, CampusLocation.name, CampusLocation.category)
        .where(condition)
        .order_by(CampusLocation.id)
    )
    return {row.id: (row.name, LocationCategory(row.category)) for row in rows}


def badge_collection(db: Session, user_id: int) -> BadgeCollectionOut:
    """Rozet koleksiyonu: lokasyonlar ve aktivite eşikleri, kazanılanların zamanıyla."""
    earned = _earned(db, user_id)
    by_location = {b.ref: b for b in earned if b.kind == BadgeKind.LOCATION}
    by_threshold = {b.ref: b for b in earned if b.kind == BadgeKind.ACTIVITY}
    places = _places(db, by_location, with_active=True)

    def _earned_at(badge: UserBadge | None) -> datetime | None:
        return _utc(badge.earned_at) if badge is not None else None

    def _is_demo(badge: UserBadge | None) -> bool:
        return badge is not None and badge.is_demo

    return BadgeCollectionOut(
        demo_mode=is_demo_account(db, user_id),
        visited_count=len(by_location),
        location_badges=[
            BadgeOut(
                kind=BadgeKind.LOCATION,
                name=name,
                location_id=location_id,
                category=category,
                threshold=None,
                earned_at=_earned_at(by_location.get(location_id)),
                is_demo=_is_demo(by_location.get(location_id)),
            )
            for location_id, (name, category) in places.items()
        ],
        activity_badges=[
            BadgeOut(
                kind=BadgeKind.ACTIVITY,
                name=name,
                location_id=None,
                category=None,
                threshold=threshold,
                earned_at=_earned_at(by_threshold.get(threshold)),
                is_demo=_is_demo(by_threshold.get(threshold)),
            )
            for threshold, name in ACTIVITY_BADGES
        ],
    )


def list_user_badges(db: Session, user_id: int, *, include_location_badges: bool) -> list[BadgeOut]:
    """Kullanıcının kazandığı rozetler: önce lokasyon (`id` sırasıyla), sonra aktivite (eşik
    sırasıyla). Profil (#31) lokasyon rozetlerini gizleme tercihini (FR-48) burada uygular."""
    earned = _earned(db, user_id)
    locations = sorted((b for b in earned if b.kind == BadgeKind.LOCATION), key=lambda b: b.ref)
    activities = sorted((b for b in earned if b.kind == BadgeKind.ACTIVITY), key=lambda b: b.ref)
    if not include_location_badges:
        locations = []
    places = _places(db, (b.ref for b in locations), with_active=False)
    return [_badge_out(b, places) for b in [*locations, *activities]]
