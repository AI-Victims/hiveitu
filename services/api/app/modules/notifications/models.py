"""Uygulama içi bildirimler (T-10.1, FR-36, FR-37, ADR-0009 §2).

Satırlar yalnızca `public.notify` / `public.notify_many` ile oluşur. Push, e-posta ya da SMS
kanalı yoktur. Bildirim, açtığı öğeyi `target_type` + `target_id` ile gösterir; öğe sonradan
silinirse istemci "artık yok" der (UC-14 E1).
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.users.public import User

TITLE_MAX = 200
_TYPE_MAX = 40


class NotificationEvent(StrEnum):
    """FR-36 olayları. Değerler API'de döner; değiştirmek istemcileri bozar."""

    THREAD_REPLY = "thread_reply"  # (a)
    GROUP_INVITATION = "group_invitation"  # (b)
    GROUP_JOIN_REQUEST = "group_join_request"  # (b)
    # (b) Eski kayıtlar: #128'den önce onay ve ret için tek tür. Artık üretilmez; yazılmış satırlar
    # listede dönmeye devam etsin diye kalır.
    GROUP_REQUEST_DECISION = "group_request_decision"
    GROUP_REQUEST_ACCEPTED = "group_request_accepted"  # (b)
    GROUP_REQUEST_REJECTED = "group_request_rejected"  # (b)
    GROUP_REMOVED = "group_removed"  # (c)
    PETITION_COMMUNITY_CREATED = "petition_community_created"  # (d)
    CONTENT_REMOVED = "content_removed"  # (e)
    LISTING_JOINED = "listing_joined"  # (f)
    LISTING_LEFT = "listing_left"  # (f)
    LISTING_UPDATED = "listing_updated"  # (f)
    LISTING_CANCELLED = "listing_cancelled"  # (f)
    BADGE_EARNED = "badge_earned"  # (g)


class NotificationTarget(StrEnum):
    """Bildirimin açtığı öğenin türü."""

    THREAD = "thread"
    COMMENT = "comment"
    ANSWER = "answer"
    STUDY_GROUP = "study_group"
    COMMUNITY = "community"
    LISTING = "listing"
    BADGE = "badge"


class Notification(Base):
    __tablename__ = "notifications_notifications"
    __table_args__ = (
        # Liste: kullanıcının bildirimleri en yeni önce (ADR-0008 cursor).
        Index(None, "user_id", "created_at", "id"),
        # Okunmamış sayısı: 30 sn'de bir sorulur (ADR-0009 §2.3).
        Index(None, "user_id", "read_at"),
        # Moderasyon: kaldırılan öğenin başlık kopyasını silerken tabloyu taramasın (ve
        # REPEATABLE READ'de taranan satırları kilitleyip yeni bildirimleri bekletmesin).
        Index(None, "target_type", "target_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    event_type: Mapped[str] = mapped_column(String(_TYPE_MAX))
    target_type: Mapped[str] = mapped_column(String(_TYPE_MAX))
    target_id: Mapped[int]
    # Olayı yapan kişi (ör. ilana katılan). Rozet gibi olaylarda yok.
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    # Olay anındaki başlığın kopyası: liste her satır için ayrıca istek atmasın diye.
    target_title: Mapped[str | None] = mapped_column(String(TITLE_MAX))
    # Servis yazar (`service._now`): tek kaynak, testte saat elle ilerletilir.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id], lazy="joined")

    @property
    def is_read(self) -> bool:
        return self.read_at is not None
