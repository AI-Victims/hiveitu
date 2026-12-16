"""İlan ve katılımcı tabloları (T-07.1, #23; FR-28, FR-29).

Zaman damgalarını servis yazar (`service._now`, testler saati değiştirir). Saklanan zamanlar
saat dilimsiz UTC'dir. Katılımcı sayısı ilan satırında tutulur; katılma, ayrılma ve kapasite
değişikliği bu satırı kilitleyerek sayacı ve kapasiteyi birlikte okur (ADR-0014 §2.2).

`removed_at` moderatörün kaldırdığı ilandır (FR-42); kaldırma #23'ün moderasyon PR'ında gelir.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.users.public import User

TITLE_MAX = 120
DESCRIPTION_MAX = 2000
PLACE_MAX = 200
CAPACITY_MIN = 1
CAPACITY_MAX = 100
_ENUM_MAX = 16


class ListingCategory(StrEnum):
    """İlan kategorileri. Değerler API'de döner; değiştirmek istemcileri bozar."""

    SPORT = "sport"
    GAME = "game"
    OTHER = "other"


class ListingStatus(StrEnum):
    """İlan durumu. Değerler API'de döner; değiştirmek istemcileri bozar."""

    ACTIVE = "active"
    CANCELLED = "cancelled"


class Listing(Base):
    __tablename__ = "listings_listings"
    __table_args__ = (
        # Liste: başlamamış ilanlar, en yakın önce; kategori süzgeciyle ya da süzgeçsiz.
        Index(None, "starts_at", "id"),
        Index(None, "category", "starts_at", "id"),
        # Profilde kullanıcının açtığı ilanlar (#31).
        Index(None, "author_id", "starts_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(String(_ENUM_MAX))
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    description: Mapped[str] = mapped_column(Text)
    place: Mapped[str] = mapped_column(String(PLACE_MAX))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capacity: Mapped[int] = mapped_column(Integer)
    participant_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(_ENUM_MAX), default=ListingStatus.ACTIVE)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    author: Mapped[User] = relationship(lazy="joined")


class ListingParticipant(Base):
    """İlana katılan kullanıcı. İlanı açan kişi katılımcı değildir."""

    __tablename__ = "listings_participants"
    __table_args__ = (UniqueConstraint("listing_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings_listings.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(lazy="joined")
