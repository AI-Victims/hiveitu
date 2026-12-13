"""Moderasyon kuyruğu ve bildirimler (T-12.1, #34; FR-40, FR-42; ADR-0013 §5–§6).

Bildirilen öğe başka bir modülün satırıdır ve yalnızca kimliğiyle tutulur; yabancı anahtar
yoktur. Dokümanı kaldırılan bir cevabın satırı silinir (ADR-0006 §5), kayıt ise okunabilir kalır.

Tür ve durum veritabanında düz metindir: yeni bir değer (ör. #23 ile `listing`) migration istemez.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.db.base import Base
from app.modules.users.public import User

REASON_MAX = 500
_TYPE_MAX = 20
# Cevap dışındaki öğelerin `answer_version`'ı. NULL değil: MySQL'de unique key tekrar eden
# NULL'ları engellemez (ADR-0013 Consequences).
NO_VERSION = 0


class ItemType(StrEnum):
    """Bildirilebilen içerik türleri. Değerler API'de döner; değiştirmek istemcileri bozar."""

    THREAD = "thread"
    COMMENT = "comment"
    ANSWER = "answer"


class ItemState(StrEnum):
    """Kuyruk durumu. Değerler API'de döner; değiştirmek istemcileri bozar."""

    OPEN = "open"
    REMOVED = "removed"
    DISMISSED = "dismissed"


class ModerationItem(Base):
    """Kuyruktaki öğe: kaç kişi bildirirse bildirsin tek satır (ADR-0013 §6.1).

    Asistan cevabının kimliği (`qa_id`, `answer_version`) çiftidir: yeniden üretilen cevap yeni
    bir öğedir (§5.5).
    """

    __tablename__ = "moderation_items"
    __table_args__ = (
        UniqueConstraint("item_type", "item_id", "answer_version"),
        # Moderatörün kuyruğu: topluluğa ve duruma göre, son bildirim üstte.
        Index(None, "community_id", "state", "last_reported_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_type: Mapped[str] = mapped_column(String(_TYPE_MAX))
    item_id: Mapped[int] = mapped_column(Integer)
    answer_version: Mapped[int] = mapped_column(Integer, default=NO_VERSION)
    # Öğeyi kimin göreceğini belirler. Boşsa yalnızca adminler görür (§6.3: ilanlar, #23).
    community_id: Mapped[int | None] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="CASCADE")
    )
    state: Mapped[str] = mapped_column(String(_TYPE_MAX), default=ItemState.OPEN)
    report_count: Mapped[int] = mapped_column(Integer, default=0)
    last_reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Kaldırılan metnin kopyası (§6.4): sonraki değişiklikler kaydı etkilemez.
    removed_text: Mapped[str | None] = mapped_column(Text)

    remover: Mapped[User | None] = relationship(foreign_keys=[removed_by], lazy="joined")

    @hybrid_property
    def open_rank(self) -> int:
        """Kuyruk sırası: açık öğeler önce."""
        return int(self.state == ItemState.OPEN)

    @open_rank.inplace.expression
    @classmethod
    def _open_rank_expression(cls) -> ColumnElement[int]:
        return (cls.state == ItemState.OPEN).cast(Integer)


class ModerationReport(Base):
    """Bir kullanıcının bildirimi. Raportörü yalnızca moderatör ve admin görür (§5.7)."""

    __tablename__ = "moderation_reports"
    # ADR-0013 Consequences: bir kullanıcı aynı öğeyi bir kez bildirir.
    __table_args__ = (UniqueConstraint("user_id", "item_type", "item_id", "answer_version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    moderation_item_id: Mapped[int] = mapped_column(
        ForeignKey("moderation_items.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    item_type: Mapped[str] = mapped_column(String(_TYPE_MAX))
    item_id: Mapped[int] = mapped_column(Integer)
    answer_version: Mapped[int] = mapped_column(Integer, default=NO_VERSION)
    reason: Mapped[str] = mapped_column(String(REASON_MAX))
    # Bildirildiği andaki metin ve sürümü (§6.2). İçerik düzenleme henüz yok: sürüm hep 1.
    reported_text: Mapped[str] = mapped_column(Text)
    content_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    reporter: Mapped[User] = relationship(lazy="joined")
