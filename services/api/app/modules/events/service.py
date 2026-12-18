"""Etkinlik yayımlama, düzenleme, iptal; takvim ve "şu an" listesi; kulüpler (FR-30–32, FR-47).

Yetki: yönetici her kulüp adına, kulüp temsilcisi yalnızca kendi kulübü adına yazar. Okumak
için giriş yeterlidir. "Şu an" sunucunun saatine göre hesaplanır (`clock.utcnow()`).
"""

from datetime import datetime

from sqlalchemy import Select, delete, exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate
from app.modules.auth.public import CurrentUser
from app.modules.locations.public import (
    LOCATION_NOT_FOUND,
    get_location,
    lock_location,
    remove_location,
)
from app.modules.users.public import Role, get_user

from . import clock
from .models import Club, ClubRepresentative, Event, EventStatus
from .schemas import ClubOut, ClubRef, EventCreate, EventLocation, EventOut, EventUpdate

_ACTIVE = EventStatus.ACTIVE.value
_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali


# ---------------------------------------------------------------------------
# Hatalar
# ---------------------------------------------------------------------------
def _club_not_found() -> NotFoundError:
    return NotFoundError("CLUB_NOT_FOUND", "Kulüp bulunamadı.")


def _event_not_found() -> NotFoundError:
    return NotFoundError("EVENT_NOT_FOUND", "Etkinlik bulunamadı.")


def _not_representative() -> ForbiddenError:
    return ForbiddenError(
        "NOT_CLUB_REPRESENTATIVE", "Yalnızca kulübün temsilcisi veya yönetici bu işlemi yapabilir."
    )


def _location_unavailable() -> AppError:
    return AppError(
        LOCATION_NOT_FOUND,
        "Seçilen kampüs lokasyonu yok veya kaldırılmış. Listeden bir lokasyon seçin.",
        status_code=422,
    )


def _ends_before_start() -> AppError:
    return AppError(
        "EVENT_ENDS_BEFORE_START",
        "Etkinliğin bitişi başlangıcından sonra olmalı.",
        status_code=422,
    )


def _cancelled() -> ConflictError:
    return ConflictError("EVENT_CANCELLED", "İptal edilmiş etkinlik değiştirilemez.")


# ---------------------------------------------------------------------------
# Yetki
# ---------------------------------------------------------------------------
def _is_admin(user: CurrentUser) -> bool:
    return user.has_any_role(Role.ADMIN)


def _represents(db: Session, user_id: int, club_id: int) -> bool:
    return bool(
        db.scalar(
            select(
                exists().where(
                    ClubRepresentative.club_id == club_id, ClubRepresentative.user_id == user_id
                )
            )
        )
    )


def _managed_club_ids(db: Session, user_id: int) -> set[int]:
    return set(
        db.scalars(select(ClubRepresentative.club_id).where(ClubRepresentative.user_id == user_id))
    )


def _require_manager(db: Session, user: CurrentUser, club_id: int) -> None:
    if not (_is_admin(user) or _represents(db, user.id, club_id)):
        raise _not_representative()


# ---------------------------------------------------------------------------
# Etkinlikler
# ---------------------------------------------------------------------------
def _to_out(event: Event, *, can_manage: bool) -> EventOut:
    return EventOut(
        id=event.id,
        title=event.title,
        description=event.description,
        starts_at=event.starts_at,
        ends_at=event.ends_at,
        status=event.status,
        club=ClubRef.model_validate(event.club),
        location=EventLocation.model_validate(event.location),
        can_manage=can_manage,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def _check_location(db: Session, location_id: int) -> None:
    # FOR SHARE: commit edene kadar nokta kaldırılamaz (remove_location_unless_upcoming).
    if get_location(db, location_id, for_share=True) is None:
        raise _location_unavailable()


def _check_times(starts_at: datetime, ends_at: datetime) -> None:
    if ends_at <= starts_at:
        raise _ends_before_start()


def _load_event(db: Session, event_id: int, *, for_update: bool = False) -> Event:
    stmt = select(Event).where(Event.id == event_id)
    if for_update:
        # Yalnızca etkinlik satırı: JOIN'deki lokasyon da kilitlenirse lokasyonu kilitleyip
        # etkinlikleri okuyan kaldırmayla deadlock olur (#182 incelemesi).
        stmt = stmt.with_for_update(of=Event)
    event = db.scalar(stmt)
    if event is None:
        raise _event_not_found()
    return event


def create_event(db: Session, user: CurrentUser, payload: EventCreate) -> EventOut:
    if db.get(Club, payload.club_id) is None:
        raise _club_not_found()
    _require_manager(db, user, payload.club_id)
    _check_location(db, payload.location_id)
    _check_times(payload.starts_at, payload.ends_at)

    now = clock.utcnow()
    event = Event(
        club_id=payload.club_id,
        location_id=payload.location_id,
        title=payload.title,
        description=payload.description,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        status=_ACTIVE,
        created_by=user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return _to_out(event, can_manage=True)


def update_event(db: Session, user: CurrentUser, event_id: int, payload: EventUpdate) -> EventOut:
    # Aynı etkinliğe eşzamanlı iptal ve düzenleme: satır kilitliyken durum ve saatler okunur.
    event = _load_event(db, event_id, for_update=True)
    _require_manager(db, user, event.club_id)
    if event.status != _ACTIVE:
        raise _cancelled()

    changes = payload.model_dump(exclude_unset=True)
    if changes.get("location_id", event.location_id) != event.location_id:
        # Değişmeyen lokasyon yeniden okunmaz: etkinliği kilitlemişken lokasyonu beklemek,
        # lokasyonu kilitleyip etkinliği bekleyen kaldırmayla deadlock olur (#182 incelemesi).
        _check_location(db, changes["location_id"])
    _check_times(changes.get("starts_at", event.starts_at), changes.get("ends_at", event.ends_at))

    for field, value in changes.items():
        setattr(event, field, value)
    event.updated_at = clock.utcnow()
    db.commit()
    db.refresh(event)
    return _to_out(event, can_manage=True)


def cancel_event(db: Session, user: CurrentUser, event_id: int) -> EventOut:
    event = _load_event(db, event_id, for_update=True)
    _require_manager(db, user, event.club_id)
    if event.status != _ACTIVE:
        raise _cancelled()
    event.status = EventStatus.CANCELLED.value
    event.updated_at = clock.utcnow()
    db.commit()
    db.refresh(event)
    return _to_out(event, can_manage=True)


def get_event(db: Session, user: CurrentUser, event_id: int) -> EventOut:
    event = _load_event(db, event_id)
    can_manage = _is_admin(user) or _represents(db, user.id, event.club_id)
    return _to_out(event, can_manage=can_manage)


def _invalid_range() -> AppError:
    return AppError("INVALID_RANGE", "`to` zamanı `from` zamanından sonra olmalı.", status_code=422)


def list_events(
    db: Session,
    user: CurrentUser,
    params: CursorParams,
    *,
    happening_now: bool = False,
    start: datetime | None = None,
    end: datetime | None = None,
    location_id: int | None = None,
    club_id: int | None = None,
) -> CursorPage[EventOut]:
    """Etkin (iptal edilmemiş) etkinlikler, başlangıç sırasıyla.

    - `happening_now`: `starts_at <= şimdi < ends_at` (FR-32).
    - `start`/`end`: bu aralıkla kesişenler (takvim, FR-31).
    - İkisi de yoksa: henüz bitmemiş olanlar.
    """
    if start is not None and end is not None and end <= start:
        raise _invalid_range()

    now = clock.utcnow()
    stmt = select(Event).where(Event.status == _ACTIVE)
    if happening_now:
        stmt = stmt.where(Event.starts_at <= now, Event.ends_at > now)
    if start is not None:
        stmt = stmt.where(Event.ends_at > start)
    if end is not None:
        stmt = stmt.where(Event.starts_at < end)
    if not happening_now and start is None:
        stmt = stmt.where(Event.ends_at > now)
    if location_id is not None:
        stmt = stmt.where(Event.location_id == location_id)
    if club_id is not None:
        stmt = stmt.where(Event.club_id == club_id)

    page = paginate(db, stmt, params, order_by=(Event.starts_at, Event.id), descending=False)
    admin = _is_admin(user)
    managed = set() if admin else _managed_club_ids(db, user.id)
    return CursorPage(
        items=[_to_out(e, can_manage=admin or e.club_id in managed) for e in page.items],
        next_cursor=page.next_cursor,
    )


def _upcoming_at(location_id: int, now: datetime) -> Select[tuple[int]]:
    return (
        select(Event.id)
        .where(Event.location_id == location_id, Event.status == _ACTIVE, Event.ends_at > now)
        .limit(1)
    )


def location_has_upcoming_events(db: Session, location_id: int) -> bool:
    """Lokasyonda süren veya başlayacak, iptal edilmemiş etkinlik var mı (FR-45)."""
    return db.scalar(_upcoming_at(location_id, clock.utcnow())) is not None


def remove_location_unless_upcoming(db: Session, location_id: int) -> None:
    """Yaklaşan etkinliği yoksa lokasyonu kaldırır (FR-45, MT-US12-08). Flush; commit çağıranın.

    1. Lokasyon `FOR UPDATE` ile kilitlenir: bu noktada etkinlik açan/taşıyan istekler
       (`FOR SHARE`) önce biter, kilit tutulurken yenisi açılamaz.
    2. Etkinlikler kilitli okumayla (`FOR SHARE`) kontrol edilir. Düz okuma REPEATABLE READ'de
       isteğin ilk okumasındaki anlık görüntüyü kullanır ve beklerken commit edilen etkinliği
       görmez (ADR-0014).
    """
    lock_location(db, location_id)
    upcoming = db.scalar(_upcoming_at(location_id, clock.utcnow()).with_for_update(read=True))
    if upcoming is not None:
        raise ConflictError(
            "LOCATION_HAS_UPCOMING_EVENTS",
            "Bu lokasyonda süren veya yaklaşan etkinlik var; önce etkinlikler taşınmalı ya da "
            "iptal edilmeli.",
        )
    remove_location(db, location_id)


# ---------------------------------------------------------------------------
# Kulüpler (admin uçları #34'te)
# ---------------------------------------------------------------------------
def list_clubs(db: Session, user: CurrentUser, params: CursorParams) -> CursorPage[ClubOut]:
    page = paginate(db, select(Club), params, order_by=(Club.name, Club.id), descending=False)
    admin = _is_admin(user)
    managed = set() if admin else _managed_club_ids(db, user.id)
    return CursorPage(
        items=[
            ClubOut(id=c.id, name=c.name, can_manage=admin or c.id in managed) for c in page.items
        ],
        next_cursor=page.next_cursor,
    )


def _club_name_in_use(db: Session, name: str) -> bool:
    return bool(db.scalar(select(exists().where(Club.name == name))))


def _club_name_taken() -> ConflictError:
    return ConflictError("CLUB_NAME_TAKEN", "Bu adla bir kulüp zaten var.")


def create_club(db: Session, *, name: str) -> ClubRef:
    """Kulüp oluşturur (flush; commit çağıranın). Aynı ad: 409 `CLUB_NAME_TAKEN`."""
    name = " ".join(name.split())
    if _club_name_in_use(db, name):
        raise _club_name_taken()
    club = Club(name=name, created_at=clock.utcnow())
    try:
        # Satır savepoint içinde eklenir: çakışmada geri alınır, oturum kullanılabilir kalır.
        with db.begin_nested():
            db.add(club)
            db.flush()
    except IntegrityError as exc:
        # Yalnızca yinelenen anahtar eşzamanlı aynı addır; diğer bütünlük hataları
        # bir hatadır ve 500 olarak görünmeli (ADR-0014 §2.3).
        if getattr(exc.orig, "args", (None,))[0] != _MYSQL_DUPLICATE_ENTRY:
            raise
        raise _club_name_taken() from exc
    return ClubRef.model_validate(club)


def add_club_representative(db: Session, club_id: int, user_id: int) -> None:
    """Kullanıcıyı kulübün temsilcisi yapar; zaten temsilciyse bir şey yapmaz (flush).

    Doğrulanmamış hesap: 409 `USER_NOT_VERIFIED`.
    """
    if db.get(Club, club_id) is None:
        raise _club_not_found()
    user = get_user(db, user_id)
    if user is None:
        raise NotFoundError("USER_NOT_FOUND", "Kullanıcı bulunamadı.")
    if not user.email_verified:
        # #177'deki rol kuralıyla aynı: hesabı adresin sahibi açmamış olabilir.
        raise ConflictError(
            "USER_NOT_VERIFIED", "E-postası doğrulanmamış bir hesap kulüp temsilcisi yapılamaz."
        )
    if _is_representative(db, club_id, user_id):
        return
    try:
        with db.begin_nested():
            db.add(ClubRepresentative(club_id=club_id, user_id=user_id))
            db.flush()
    except IntegrityError as exc:
        # Eşzamanlı aynı ekleme (çift tıklama): yalnızca 1062 "zaten temsilci" demektir.
        if getattr(exc.orig, "args", (None,))[0] != _MYSQL_DUPLICATE_ENTRY:
            raise


def _is_representative(db: Session, club_id: int, user_id: int) -> bool:
    return db.get(ClubRepresentative, (club_id, user_id)) is not None


def remove_club_representative(db: Session, club_id: int, user_id: int) -> None:
    """Temsilciliği geri alır; temsilci değilse bir şey yapmaz. Bilinmeyen kulüp: 404."""
    if db.get(Club, club_id) is None:
        raise _club_not_found()
    # Doğrudan `DELETE`: oturumdaki eski görüntü satırı hâlâ var sanabilir.
    db.execute(
        delete(ClubRepresentative).where(
            ClubRepresentative.club_id == club_id, ClubRepresentative.user_id == user_id
        )
    )


def represented_club_ids(db: Session, user_id: int) -> set[int]:
    """Kullanıcının temsilcisi olduğu kulüpler, kilitli okumayla (en son commit edilmiş hâl).

    Rol senkronu (#218) bununla karar verir: düz okuma, aynı anda commit edilen bir atamayı
    veya geri almayı görmezdi (ADR-0014). Çağıran önce kullanıcı satırını kilitler.
    """
    rows = db.scalars(
        select(ClubRepresentative.club_id)
        .where(ClubRepresentative.user_id == user_id)
        .with_for_update(read=True)
    )
    return set(rows)


def list_club_representative_ids(
    db: Session, club_id: int, params: CursorParams
) -> CursorPage[int]:
    """Kulübün temsilcileri (kullanıcı id'leri, artan). Bilinmeyen kulüp: 404."""
    if db.get(Club, club_id) is None:
        raise _club_not_found()
    page = paginate(
        db,
        select(ClubRepresentative).where(ClubRepresentative.club_id == club_id),
        params,
        order_by=(ClubRepresentative.user_id,),
        descending=False,
    )
    return CursorPage(items=[row.user_id for row in page.items], next_cursor=page.next_cursor)
