from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.modules.locations.public import LocationCategory

from .models import BadgeKind


class CheckInIn(BaseModel):
    """Check-in isteği (ADR-0010 §2.2). Konum yalnızca yarıçap kontrolünde kullanılır ve
    saklanmaz (NFR-10). Konumsuz istek demo modudur (FR-35, ADR-0010 §4): yalnızca demo hesabı."""

    location_id: int = Field(gt=0)
    latitude: float | None = Field(
        default=None,
        ge=-90,
        le=90,
        description="Cihazın o anki enlemi (WGS 84). Boylamla birlikte; ikisi de yoksa demo modu.",
    )
    longitude: float | None = Field(
        default=None,
        ge=-180,
        le=180,
        description="Cihazın o anki boylamı (WGS 84). Enlemle birlikte; ikisi de yoksa demo modu.",
    )
    accuracy_m: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
        description="Cihazın bildirdiği doğruluk (metre). Alınır ama v1'de karara katılmaz "
        "(ADR-0010 Consequences). Yalnızca konumla birlikte.",
    )

    @model_validator(mode="after")
    def _position_is_whole(self) -> Self:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Enlem ve boylam birlikte gönderilmeli.")
        if self.latitude is None and self.accuracy_m is not None:
            raise ValueError("Doğruluk yalnızca konumla birlikte gönderilir.")
        return self

    @property
    def is_demo(self) -> bool:
        """Konumsuz istek: demo modu."""
        return self.latitude is None


class BadgeOut(BaseModel):
    kind: BadgeKind
    name: str
    location_id: int | None = Field(description="Lokasyon rozetinde lokasyon; aktivitede boş.")
    category: LocationCategory | None = Field(
        description="Lokasyon rozetinde noktanın kategorisi (ikon için); aktivitede boş."
    )
    threshold: int | None = Field(
        description="Aktivite rozetinde gereken farklı lokasyon sayısı; lokasyon rozetinde boş."
    )
    earned_at: datetime | None = Field(description="Kazanılmadıysa boş.")
    is_demo: bool = Field(
        description="Demo check-in'le kazanıldı (FR-35, ADR-0010 §4); istatistiklerde sayılmaz. "
        "Kazanılmadıysa `false`."
    )


class CheckInOut(BaseModel):
    location_id: int
    checked_in_at: datetime = Field(description="Bugünkü check-in'in zamanı (tekrarda ilki).")
    is_repeat: bool = Field(
        description="Bu lokasyonda bugün zaten check-in yapılmıştı: yeni kayıt ve rozet yok."
    )
    new_badges: list[BadgeOut] = Field(description="Bu check-in'le kazanılan rozetler.")
    is_demo: bool = Field(
        description="Bugünkü check-in demo modunda yapıldı (FR-35; tekrarda ilki)."
    )


class BadgeCollectionOut(BaseModel):
    demo_mode: bool = Field(
        description="Hesap demo hesabı: konumsuz check-in yapabilir (FR-35, ADR-0010 §4)."
    )
    visited_count: int = Field(description="Check-in yapılan farklı lokasyon sayısı.")
    location_badges: list[BadgeOut] = Field(
        description="Kaldırılmamış her lokasyon ve kazanılmış olup sonradan kaldırılanlar, "
        "lokasyon `id` sırasıyla."
    )
    activity_badges: list[BadgeOut] = Field(description="Eşik sırasıyla.")
