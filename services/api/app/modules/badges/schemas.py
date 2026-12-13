from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.locations.public import LocationCategory

from .models import BadgeKind


class CheckInIn(BaseModel):
    """Check-in isteği (ADR-0010 §2.2). Konum yalnızca yarıçap kontrolünde kullanılır ve
    saklanmaz (NFR-10)."""

    location_id: int = Field(gt=0)
    latitude: float = Field(ge=-90, le=90, description="Cihazın o anki enlemi (WGS 84).")
    longitude: float = Field(ge=-180, le=180, description="Cihazın o anki boylamı (WGS 84).")
    accuracy_m: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
        description="Cihazın bildirdiği doğruluk (metre). Alınır ama v1'de karara katılmaz "
        "(ADR-0010 Consequences).",
    )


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


class CheckInOut(BaseModel):
    location_id: int
    checked_in_at: datetime = Field(description="Bugünkü check-in'in zamanı (tekrarda ilki).")
    is_repeat: bool = Field(
        description="Bu lokasyonda bugün zaten check-in yapılmıştı: yeni kayıt ve rozet yok."
    )
    new_badges: list[BadgeOut] = Field(description="Bu check-in'le kazanılan rozetler.")


class BadgeCollectionOut(BaseModel):
    visited_count: int = Field(description="Check-in yapılan farklı lokasyon sayısı.")
    location_badges: list[BadgeOut] = Field(
        description="Kaldırılmamış her lokasyon ve kazanılmış olup sonradan kaldırılanlar, "
        "lokasyon `id` sırasıyla."
    )
    activity_badges: list[BadgeOut] = Field(description="Eşik sırasıyla.")
