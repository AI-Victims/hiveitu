"""Moderasyon kuyruğu, bildirimler ve AI kontrolleri (T-12.1, #34; FR-40–FR-42; ADR-0013).

Bildirilen öğe başka bir modülün satırıdır ve yalnızca kimliğiyle tutulur; yabancı anahtar
yoktur. Dokümanı kaldırılan bir cevabın satırı silinir (ADR-0006 §5), kayıt ise okunabilir kalır.

Tür ve durum veritabanında düz metindir: yeni bir değer (ör. #23 ile `listing`) migration istemez.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship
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
    LISTING = "listing"


class ItemState(StrEnum):
    """Kuyruk durumu. Değerler API'de döner; değiştirmek istemcileri bozar."""

    OPEN = "open"
    REMOVED = "removed"
    DISMISSED = "dismissed"


class CheckStatus(StrEnum):
    """AI kontrolünün durumu (ADR-0013 §3.1).

    `skipped`: içerik kontrol edilmeden kaldırılmış ya da silinmiş; AI'a sorulmaz.
    """

    PENDING = "pending"
    CHECKED = "checked"
    UNCHECKED = "unchecked"
    SKIPPED = "skipped"


class CheckCategory(StrEnum):
    """AI'ın verebileceği kategoriler (ADR-0013 §2.1). Değerler API'de döner."""

    HARASSMENT = "harassment"
    HATE = "hate"
    SEXUAL = "sexual"
    SPAM = "spam"
    OTHER = "other"
    NONE = "none"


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
    # Son bildirim; hiç bildirilmemiş öğede AI'ın işaretlediği an.
    last_reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Son reddetme ve o andaki `report_count` (#422). Reddetme zamanı bilinmeyen eski satırlarda
    # `dismissed_at` boş, sayı doludur. `server_default`: deploy sırasında eski sürüm bu sütunu
    # bilmeden satır ekler.
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dismissed_report_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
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

    @hybrid_property
    def new_report_count(self) -> int:
        """Son reddetmeden sonraki bildirimler; hiç reddedilmemiş öğede hepsi."""
        return self.report_count - self.dismissed_report_count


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
    # Bildirildiği andaki metin ve sürümü (§6.2). Sürüm öğenin kontrol satırından gelir; kontrol
    # satırı olmayan öğede (asistan cevabı) 1.
    reported_text: Mapped[str] = mapped_column(Text)
    content_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    reporter: Mapped[User] = relationship(lazy="joined")


class ModerationCheck(Base):
    """Başlık ya da yorumun AI kontrolü (FR-41); öğe başına tek satır.

    Kuyruktan ayrıdır: her yeni içeriğin satırı olur, kuyruğa yalnızca işaretlenen girer. Skor ve
    metin yalnızca `checked` satırda doludur.
    """

    __tablename__ = "moderation_checks"
    __table_args__ = (
        UniqueConstraint("item_type", "item_id"),
        # Yeniden deneme: duruma göre, en eski deneme önce.
        Index(None, "check_status", "check_started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_type: Mapped[str] = mapped_column(String(_TYPE_MAX))
    item_id: Mapped[int] = mapped_column(Integer)
    # İlanların (#23) topluluğu yoktur; onları yalnızca adminler görür (§6.3).
    community_id: Mapped[int | None] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="CASCADE")
    )
    check_status: Mapped[str] = mapped_column(String(_TYPE_MAX), default=CheckStatus.PENDING)
    check_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # AI'ın geçersiz yanıt sayısı; sınıra ulaşan öğe yeniden denenmez. Kesintiler sayılmaz.
    # `server_default`: deploy sırasında eski sürüm bu sütunu bilmeden satır ekler.
    invalid_answers: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Ücreti ödenen AI yanıtı sayısı (geçerli ya da geçersiz). Sonucu yazılamayan öğenin de sınırı
    # olsun diye sonuçtan önce artar; hiç azalmaz (#227).
    paid_answers: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Her düzenlemede artar (`recheck_content`, #23). Sonuç yalnızca kontrol edilen sürüme yazılır
    # (§2.7).
    content_version: Mapped[int] = mapped_column(Integer, default=1)
    score: Mapped[float | None] = mapped_column(Numeric(5, 4, asdecimal=False))
    category: Mapped[str | None] = mapped_column(String(_TYPE_MAX))
    reason: Mapped[str | None] = mapped_column(String(REASON_MAX))
    # Kontrol edilen metnin kopyası (§6.2).
    checked_text: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ModerationFlag(Base):
    """AI'ın işaretlediği bir sürüm (ADR-0013 §6.2, #274); sürüm başına tek satır.

    Kontrol satırı öğe başına tektir ve her yeni sürümde ezilir. İşaret burada kalır: yazar
    düzenleyerek işaretlenen metni kuyruktan gizleyemez. İçerik silinse de kalır (bildirimler gibi).
    """

    __tablename__ = "moderation_flags"
    __table_args__ = (UniqueConstraint("item_type", "item_id", "content_version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_type: Mapped[str] = mapped_column(String(_TYPE_MAX))
    item_id: Mapped[int] = mapped_column(Integer)
    content_version: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Numeric(5, 4, asdecimal=False))
    category: Mapped[str] = mapped_column(String(_TYPE_MAX))
    reason: Mapped[str] = mapped_column(String(REASON_MAX))
    flagged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# AI'ın işaretlediği sürümlerin en yüksek puanı; işaret yoksa 0 (#422). `paginate` cursor için
# değeri nesneden de okur, bu yüzden hybrid değil. `deferred`: yalnızca isteyen sorgu (`undefer`)
# yükler; kilitli okumalar işaret tablosuna dokunmaz.
ModerationItem.max_flag_score = column_property(
    func.coalesce(
        select(func.max(ModerationFlag.score))
        .where(
            ModerationFlag.item_type == ModerationItem.item_type,
            ModerationFlag.item_id == ModerationItem.item_id,
        )
        .correlate_except(ModerationFlag)
        .scalar_subquery(),
        0,
    ),
    deferred=True,
)
