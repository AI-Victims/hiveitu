"""Check-in'ler ve rozetler (T-09.1, #29; FR-33, FR-34; ADR-0010 §3).

Gizlilik (NFR-10): hiçbir tabloda enlem, boylam ya da doğruluk sütunu yoktur. Check-in yalnızca
kimin, hangi lokasyonda, hangi gün check-in yaptığını tutar.
"""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

_KIND_MAX = 20


class BadgeKind(StrEnum):
    """Değerler API'de döner; değiştirmek istemcileri bozar."""

    LOCATION = "location"  # lokasyondaki ilk check-in; `ref` lokasyon id'si
    ACTIVITY = "activity"  # farklı lokasyon sayısı eşiği; `ref` eşik


class CheckIn(Base):
    """Bir kullanıcının bir lokasyondaki günlük check-in'i (ADR-0010 §3.3–3.4).

    Gün İstanbul saatine göredir. Aynı gün tekrar eden check-in yeni satır yazmaz.
    `is_demo`: demo hesabının konumsuz check-in'i (FR-35, #190); istatistiklerde sayılmaz.
    """

    __tablename__ = "badges_checkins"
    __table_args__ = (UniqueConstraint("user_id", "location_id", "checked_in_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Lokasyonlar silinmez, kaldırıldı olarak işaretlenir (#26): satır yerinde kalır.
    location_id: Mapped[int] = mapped_column(ForeignKey("locations_campus_locations.id"))
    checked_in_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class UserBadge(Base):
    """Kazanılmış rozet. Unique key aynı rozetin ikinci kez verilmesini engeller (FR-34)."""

    __tablename__ = "badges_user_badges"
    __table_args__ = (UniqueConstraint("user_id", "kind", "ref"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(_KIND_MAX))
    ref: Mapped[int] = mapped_column(Integer)
    earned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Demo check-in'le kazanıldı (FR-35, ADR-0010 §4): istatistiklerde sayılmaz.
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class BadgeProgress(Base):
    """Kullanıcının check-in yaptığı farklı lokasyon sayısı.

    Check-in bu satırı kilitler (ADR-0014 §2.4): aynı kullanıcının check-in'leri sırayla
    sayılır, eşik rozeti kaçmaz ve iki kez verilmez.
    """

    __tablename__ = "badges_progress"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    visited_count: Mapped[int] = mapped_column(Integer, default=0)
