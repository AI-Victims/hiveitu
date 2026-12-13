"""Kulüpler, kulüp temsilcileri ve etkinlikler (T-08.1, FR-30–FR-32, FR-47).

- Bir kullanıcı ancak `events_club_representatives`'te o kulüple satırı varsa o kulübün
  temsilcisidir; temsilciliği geri almak satırı silmektir (MT-US12-07). Kulüp oluşturma ve
  temsilci atama uçları #34'tedir (admin) ve `public.py` üzerinden yapılır.
- Etkinlik yalnızca tanımlı bir kampüs lokasyonunda açılır (`location_id`); koordinat sütunu
  yoktur (UC-11, ADR-0010). Lokasyon silinemez, kaldırıldı olarak işaretlenir (FR-45).
- Etkinlik silinmez, iptal edilir (`status = cancelled`).
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.locations.public import CampusLocation

from . import clock

CLUB_NAME_MAX = 120
TITLE_MAX = 200
DESCRIPTION_MAX = 2000
STATUS_MAX = 16


class EventStatus(StrEnum):
    ACTIVE = "active"
    CANCELLED = "cancelled"


class Club(Base):
    __tablename__ = "events_clubs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(CLUB_NAME_MAX), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: clock.utcnow()
    )


class ClubRepresentative(Base):
    __tablename__ = "events_club_representatives"

    club_id: Mapped[int] = mapped_column(
        ForeignKey("events_clubs.id", ondelete="CASCADE"), primary_key=True
    )
    # "Yönetebildiğim kulüpler" sorgusu kullanıcıdan başlar.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class Event(Base):
    __tablename__ = "events_events"
    __table_args__ = (
        # Takvim / "şu an" listesi: etkin olanlar, başlangıç sırasıyla.
        Index(None, "status", "starts_at", "id"),
        # Lokasyon filtresi ve "yaklaşan etkinliği var mı" kontrolü (FR-45).
        Index(None, "location_id", "starts_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("events_clubs.id"), index=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations_campus_locations.id"))
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    description: Mapped[str] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(STATUS_MAX),
        default=EventStatus.ACTIVE.value,
        server_default=EventStatus.ACTIVE.value,
    )
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: clock.utcnow()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: clock.utcnow()
    )

    club: Mapped[Club] = relationship(lazy="joined")
    location: Mapped[CampusLocation] = relationship(lazy="joined")
