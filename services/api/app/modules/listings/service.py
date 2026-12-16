"""T-07.1 iş mantığı: sosyal ilanlar (FR-28), katılma, ayrılma ve kapasite (FR-29).

- İlanı herkes (giriş yapan) görür; açan kişi düzenler ve iptal eder. Katılımcı isimlerini
  yalnızca açan kişi ve katılımcılar görür; sayıyı herkes.
- Açan kişi kapasiteye dahil değildir ve kendi ilanına katılamaz.
- Başlamış ilanda katılma, ayrılma, düzenleme ve iptal 409 `LISTING_STARTED`; detay açık kalır.
  "Şimdi" sunucunun saatidir (`_now`).
- İptal edilen ilan listede `cancelled` olarak kalır. Moderatörün kaldırdığı ilan listede yer
  almaz; detayda metni boştur (FR-42). Bu iki ilandan ayrılmak serbesttir, katılmak değil.

Eşzamanlılık (ADR-0014 §2.2): katılma, ayrılma, düzenleme ve iptal önce ilan satırını
`FOR UPDATE` ile kilitler, sonra kontrol edip yazar. Kapasite ve katılımcı sayısı aynı satırda
olduğu için iki istek son yeri, ya da katılma ile kapasite düşürme aynı yeri birlikte alamaz.
Katılımcı satırı unique key ile korunur (`_insert_once`, yalnızca `1062`).
"""

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate
from app.modules.auth.public import CurrentUser

from .models import Listing, ListingParticipant, ListingStatus
from .schemas import ListingCreate, ListingOut, ListingUpdate, ListingUserOut

_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali


def _now() -> datetime:
    """Naive UTC, saniyeye kesilmiş (tablolar böyle saklar). Testler bunu değiştirir."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


# ---------------------------------------------------------------------------
# Hatalar
# ---------------------------------------------------------------------------
def _not_found() -> NotFoundError:
    return NotFoundError("LISTING_NOT_FOUND", "İlan bulunamadı.")


def _not_owner() -> ForbiddenError:
    return ForbiddenError("NOT_LISTING_OWNER", "Bu işlemi yalnızca ilanı açan kişi yapabilir.")


def _in_past() -> AppError:
    return AppError("LISTING_IN_PAST", "İlanın zamanı gelecekte olmalı.", status_code=422)


def _started() -> ConflictError:
    return ConflictError("LISTING_STARTED", "İlanın zamanı geçti; artık değiştirilemez.")


def _cancelled() -> ConflictError:
    return ConflictError("LISTING_CANCELLED", "Bu ilan iptal edildi.")


def _removed() -> ConflictError:
    # ADR-0013 §6.5: kaldırılan içeriğin düzenlenmesi `ITEM_REMOVED` ile reddedilir.
    return ConflictError("ITEM_REMOVED", "Bu ilan bir moderatör tarafından kaldırıldı.")


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _insert_once(db: Session, row: object) -> bool:
    """Satırı SAVEPOINT içinde ekler; unique ihlalinde (zaten var) `False` döner.

    Diğer bütünlük hataları yeniden fırlatılır (ADR-0014 §2.3).
    """
    try:
        with db.begin_nested():
            db.add(row)
        return True
    except IntegrityError as exc:
        if getattr(exc.orig, "args", (None,))[0] == _MYSQL_DUPLICATE_ENTRY:
            return False
        raise


def _locked(db: Session, listing_id: int) -> Listing:
    """İlan satırını `FOR UPDATE` ile kilitleyip güncel hâliyle okur.

    Yalnızca ilan satırı kilitlenir: JOIN'deki yazar satırı kilitlenmez.
    """
    listing = db.scalars(
        select(Listing)
        .where(Listing.id == listing_id)
        .with_for_update(of=Listing)
        .execution_options(populate_existing=True)
    ).one_or_none()
    if listing is None:
        raise _not_found()
    return listing


def _is_participant(db: Session, listing_id: int, user_id: int) -> bool:
    """FOR SHARE: transaction'ın eski görüntüsü yerine son commit'i görür (istek, kimlik
    doğrulamada görüntüyü ilan kilidinden önce sabitlemiştir)."""
    return (
        db.scalar(
            select(ListingParticipant.id)
            .where(
                ListingParticipant.listing_id == listing_id, ListingParticipant.user_id == user_id
            )
            .with_for_update(read=True)
        )
        is not None
    )


def _require_upcoming(listing: Listing) -> None:
    if listing.starts_at <= _now():
        raise _started()


def _require_editable(listing: Listing, user: CurrentUser) -> None:
    """Düzenleme ve iptal: yalnızca açan kişi, kaldırılmamış ve başlamamış ilanda."""
    if listing.author_id != user.id:
        raise _not_owner()
    if listing.removed_at is not None:
        raise _removed()
    _require_upcoming(listing)


def _out(
    user: CurrentUser,
    listing: Listing,
    *,
    is_participant: bool,
    participants: list[ListingUserOut] | None,
) -> ListingOut:
    removed = listing.removed_at is not None
    return ListingOut(
        id=listing.id,
        category=listing.category,
        title="" if removed else listing.title,
        description="" if removed else listing.description,
        place="" if removed else listing.place,
        starts_at=listing.starts_at,
        capacity=listing.capacity,
        participant_count=listing.participant_count,
        status=listing.status,
        is_removed=removed,
        author=ListingUserOut(id=listing.author.id, full_name=listing.author.full_name),
        can_manage=listing.author_id == user.id,
        is_participant=is_participant,
        participants=participants,
        created_at=listing.created_at,
        updated_at=listing.updated_at,
    )


def _detail(db: Session, user: CurrentUser, listing: Listing) -> ListingOut:
    """Detay: katılımcı isimleri yalnızca açan kişiye ve katılımcılara, kaldırılmamış ilanda."""
    rows = db.scalars(
        select(ListingParticipant)
        .where(ListingParticipant.listing_id == listing.id)
        .order_by(ListingParticipant.joined_at, ListingParticipant.id)
    ).all()
    is_participant = any(row.user_id == user.id for row in rows)
    participants = None
    if listing.removed_at is None and (is_participant or listing.author_id == user.id):
        participants = [
            ListingUserOut(id=row.user_id, full_name=row.user.full_name) for row in rows
        ]
    return _out(user, listing, is_participant=is_participant, participants=participants)


# ---------------------------------------------------------------------------
# Okuma
# ---------------------------------------------------------------------------
def list_listings(
    db: Session, user: CurrentUser, params: CursorParams, *, category: str | None
) -> CursorPage[ListingOut]:
    """Başlamamış ilanlar, en yakın önce; iptal edilenler dahil, kaldırılanlar hariç."""
    stmt = select(Listing).where(Listing.starts_at > _now(), Listing.removed_at.is_(None))
    if category is not None:
        stmt = stmt.where(Listing.category == category)
    page = paginate(db, stmt, params, order_by=(Listing.starts_at, Listing.id), descending=False)
    mine = set(
        db.scalars(
            select(ListingParticipant.listing_id).where(
                ListingParticipant.user_id == user.id,
                ListingParticipant.listing_id.in_([listing.id for listing in page.items]),
            )
        )
    )
    items = [
        _out(user, listing, is_participant=listing.id in mine, participants=None)
        for listing in page.items
    ]
    return CursorPage(items=items, next_cursor=page.next_cursor)


def get_listing(db: Session, user: CurrentUser, listing_id: int) -> ListingOut:
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise _not_found()
    return _detail(db, user, listing)


# ---------------------------------------------------------------------------
# Yazma
# ---------------------------------------------------------------------------
def create_listing(db: Session, user: CurrentUser, payload: ListingCreate) -> ListingOut:
    now = _now()
    if payload.starts_at <= now:
        raise _in_past()
    listing = Listing(
        author_id=user.id,
        category=payload.category,
        title=payload.title,
        description=payload.description,
        place=payload.place,
        starts_at=payload.starts_at,
        capacity=payload.capacity,
        participant_count=0,
        status=ListingStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return _detail(db, user, listing)


def update_listing(
    db: Session, user: CurrentUser, listing_id: int, payload: ListingUpdate
) -> ListingOut:
    listing = _locked(db, listing_id)
    _require_editable(listing, user)
    if listing.status == ListingStatus.CANCELLED:
        raise _cancelled()
    # Değişmeyen alanlar atılır: hiçbir şey değişmediyse ilan düzenlenmiş sayılmaz.
    changes = {
        field: value
        for field, value in payload.model_dump(exclude_unset=True).items()
        if getattr(listing, field) != value
    }
    if not changes:
        db.commit()  # kilidi bırakır
        return _detail(db, user, listing)
    if "starts_at" in changes and changes["starts_at"] <= _now():
        raise _in_past()
    if "capacity" in changes and changes["capacity"] < listing.participant_count:
        raise ConflictError(
            "CAPACITY_BELOW_PARTICIPANTS",
            "Kapasite katılımcı sayısının altına indirilemez.",
            details={"participant_count": listing.participant_count},
        )
    for field, value in changes.items():
        setattr(listing, field, value)
    listing.updated_at = _now()
    db.commit()
    return _detail(db, user, listing)


def cancel_listing(db: Session, user: CurrentUser, listing_id: int) -> ListingOut:
    """İlanı iptal eder; katılımcılar kalır. Zaten iptal edildiyse bir şey değişmez."""
    listing = _locked(db, listing_id)
    _require_editable(listing, user)
    if listing.status != ListingStatus.CANCELLED:
        listing.status = ListingStatus.CANCELLED
        listing.updated_at = _now()
    db.commit()
    return _detail(db, user, listing)


def join(db: Session, user: CurrentUser, listing_id: int) -> ListingOut:
    """İlana katılır. Zaten katılımcıysa bir şey değişmez; doluysa 409 `LISTING_FULL`."""
    listing = _locked(db, listing_id)
    if listing.removed_at is not None:
        raise _removed()
    if listing.status == ListingStatus.CANCELLED:
        raise _cancelled()
    _require_upcoming(listing)
    if listing.author_id == user.id:
        raise ConflictError("CANNOT_JOIN_OWN_LISTING", "Kendi ilanınıza katılamazsınız.")
    if not _is_participant(db, listing.id, user.id):
        if listing.participant_count >= listing.capacity:
            raise ConflictError("LISTING_FULL", "İlanın kapasitesi doldu.")
        row = ListingParticipant(listing_id=listing.id, user_id=user.id, joined_at=_now())
        if _insert_once(db, row):
            listing.participant_count += 1
    db.commit()
    return _detail(db, user, listing)


def leave(db: Session, user: CurrentUser, listing_id: int) -> ListingOut:
    """İlandan ayrılır. Katılımcı değilse bir şey değişmez. İptal edilmiş ya da kaldırılmış
    ilandan da ayrılınabilir; başlamış ilandan ayrılınamaz."""
    listing = _locked(db, listing_id)
    _require_upcoming(listing)
    deleted = db.execute(
        delete(ListingParticipant).where(
            ListingParticipant.listing_id == listing.id, ListingParticipant.user_id == user.id
        )
    ).rowcount
    if deleted:
        listing.participant_count -= deleted
    db.commit()
    return _detail(db, user, listing)
