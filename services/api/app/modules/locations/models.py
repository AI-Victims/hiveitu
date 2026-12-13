"""Kampüs lokasyonları (T-08.1, FR-31, FR-45; ADR-0010 §1).

Her lokasyon bir nokta (enlem, boylam) ve metre cinsinden check-in yarıçapıdır. Koordinatlar
binaları tanımlar, kişileri değil: kullanıcı konumu hiçbir tabloda tutulmaz (NFR-10).
`code` seed anahtarıdır; yönetici adı veya yarıçapı değiştirse de seed aynı satırı tanır.
`removed_at` dolu satır kaldırılmıştır: listelerde görünmez ve yeni etkinliğe seçilemez, ama
geçmiş etkinlikler ona bağlı kaldığı için silinmez (FR-45, #34).
"""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import DateTime, Numeric, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CODE_MAX = 48
NAME_MAX = 120
CATEGORY_MAX = 24


class LocationCategory(StrEnum):
    ACADEMIC = "academic"
    LIBRARY = "library"
    DINING = "dining"
    SPORTS = "sports"
    SOCIAL = "social"
    ADMINISTRATION = "administration"
    TRANSPORT = "transport"
    RESEARCH = "research"


class CampusLocation(Base):
    __tablename__ = "locations_campus_locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(CODE_MAX), unique=True)
    name: Mapped[str] = mapped_column(String(NAME_MAX))
    category: Mapped[str] = mapped_column(String(CATEGORY_MAX))
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    checkin_radius_m: Mapped[int] = mapped_column(SmallInteger)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
