"""Bildirim üretme ve bildirim merkezi (T-10.1, FR-36, FR-37, ADR-0009 §2)."""

import logging
from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate

from .models import TITLE_MAX, Notification, NotificationEvent, NotificationTarget

logger = logging.getLogger(__name__)

NOTIFICATION_NOT_FOUND = "NOTIFICATION_NOT_FOUND"


def _now() -> datetime:
    """Naive UTC (MySQL DATETIME). Testler bunu değiştirir."""
    return datetime.now(UTC).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Üretme (public)
# ---------------------------------------------------------------------------
def notify(
    db: Session,
    *,
    user_id: int,
    event: NotificationEvent,
    target_type: NotificationTarget,
    target_id: int,
    actor_id: int | None = None,
    target_title: str | None = None,
) -> None:
    """`user_id`'ye bir bildirim yazar (FR-36).

    Çağıran **kendi işlemini commit ettikten sonra** çağırır (ADR-0009 §2.2); oturumda commit
    edilmemiş değişiklik varsa `RuntimeError` (kod hatası). Bu fonksiyon
    bildirimi commit eder; veritabanı hatasında geri alır, loglar ve hata **fırlatmaz**:
    bildirim yazılamadı diye asıl işlem başarısız olmamalı. Olayı yapan kişi alıcıysa
    (`actor_id == user_id`) bir şey yazılmaz.

    Bilinmeyen `event` / `target_type` bir kod hatasıdır: `ValueError`.
    """
    notify_many(
        db,
        user_ids=[user_id],
        event=event,
        target_type=target_type,
        target_id=target_id,
        actor_id=actor_id,
        target_title=target_title,
    )


def notify_many(
    db: Session,
    *,
    user_ids: Iterable[int],
    event: NotificationEvent,
    target_type: NotificationTarget,
    target_id: int,
    actor_id: int | None = None,
    target_title: str | None = None,
) -> None:
    """Aynı olayı her alıcıya bir kez yazar (ör. FR-36 (d): imzalayanların hepsi).

    Tekrar eden alıcılar bir kez sayılır, olayı yapan kişi atlanır. Kurallar `notify` ile aynı;
    hata olursa hiçbir alıcıya yazılmaz (yarım liste yerine log'da görünen tek bir hata).
    """
    event = NotificationEvent(event)
    target_type = NotificationTarget(target_type)
    if db.new or db.dirty or db.deleted:
        # Kod hatası: aşağıdaki commit çağıranın yarım işini de commit ederdi.
        raise RuntimeError("notify, çağıranın işlemi commit edildikten sonra çağrılmalı.")
    recipients = [uid for uid in dict.fromkeys(user_ids) if uid != actor_id]
    if not recipients:
        return

    now = _now()
    title = target_title[:TITLE_MAX] if target_title is not None else None
    try:
        # Ekleme hatası yalnızca bu savepoint'i geri alır; oturumdaki başka bir şeye dokunmaz.
        with db.begin_nested():
            db.add_all(
                Notification(
                    user_id=uid,
                    event_type=event,
                    target_type=target_type,
                    target_id=target_id,
                    actor_id=actor_id,
                    target_title=title,
                    created_at=now,
                )
                for uid in recipients
            )
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise
    except Exception as exc:
        # Yalnızca hata türü ve veritabanı hata kodu loglanır: SQLAlchemy hata metni SQL
        # parametrelerini (başlık gibi kullanıcı içeriğini) taşır; kullanıcı girdisi loglanmaz
        # (services/api/AGENTS.md).
        logger.error(
            "Bildirim yazılamadı: event=%s target=%s:%s alıcı_sayısı=%d hata=%s hata_kodu=%s",
            event.value,
            target_type.value,
            target_id,
            len(recipients),
            type(exc).__name__,
            _db_error_code(exc),
        )


def _db_error_code(exc: Exception) -> int | str:
    """MySQL hata kodu (ör. 1452 yabancı anahtar, 2013 bağlantı koptu); yoksa `-`."""
    args = getattr(getattr(exc, "orig", None), "args", ())
    return args[0] if args and isinstance(args[0], int) else "-"


# ---------------------------------------------------------------------------
# Bildirim merkezi
# ---------------------------------------------------------------------------
def list_notifications(
    db: Session, *, user_id: int, params: CursorParams
) -> CursorPage[Notification]:
    """Kullanıcının bildirimleri, en yeni önce (UC-14 adım 2)."""
    stmt = select(Notification).where(Notification.user_id == user_id)
    return paginate(db, stmt, params, order_by=(Notification.created_at, Notification.id))


def count_unread(db: Session, *, user_id: int) -> int:
    stmt = select(func.count()).where(
        Notification.user_id == user_id, Notification.read_at.is_(None)
    )
    return db.scalar(stmt) or 0


def mark_read(db: Session, *, user_id: int, notification_id: int) -> None:
    """Bir bildirimi okundu yapar. Zaten okunduysa ilk okunma zamanı kalır.

    Başkasının bildirimi de bulunamadı sayılır (varlığı sızmasın).
    """
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise NotFoundError(NOTIFICATION_NOT_FOUND, "Bildirim bulunamadı.")
    if notification.read_at is None:
        notification.read_at = _now()
        db.commit()


def mark_all_read(db: Session, *, user_id: int) -> None:
    """Kullanıcının okunmamış bütün bildirimlerini okundu yapar (UC-14 A1)."""
    db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        .values(read_at=_now())
        .execution_options(synchronize_session=False)
    )
    db.commit()


# ---------------------------------------------------------------------------
# Moderasyon (public)
# ---------------------------------------------------------------------------
def clear_target_title(db: Session, *, target_type: NotificationTarget, target_id: int) -> None:
    """Bir öğeye ait bildirimlerdeki başlık kopyasını siler (FR-42).

    Moderatör içeriği kaldırınca çağrılır; kaldırılan başlık bildirim merkezlerinde kalmasın.
    Yalnızca `flush` yapar: kaldırma ile aynı transaction'da kalır, commit çağıranındır.
    """
    target_type = NotificationTarget(target_type)
    db.execute(
        update(Notification)
        .where(Notification.target_type == target_type, Notification.target_id == target_id)
        .values(target_title=None)
        .execution_options(synchronize_session=False)
    )
