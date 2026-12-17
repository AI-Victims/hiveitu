from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from .models import DESCRIPTION_MAX, TITLE_MAX

EventStatusValue = Literal["active", "cancelled"]


def _as_utc(value: datetime) -> datetime:
    """MySQL DATETIME saat dilimsiz döner; değer UTC'dir. Yanıtta `Z` ile gösterilir."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# Ürün kararı (#270): UTC'ye çevrilmiş zaman 2100 yılından sonra olamaz.
MAX_YEAR = 2100


def to_naive_utc(value: datetime) -> datetime:
    """İstemcinin saat dilimli zamanı UTC'ye çevrilir ve saniyeye yuvarlanır (MySQL DATETIME).

    Pydantic yalnızca `ValueError`'ı 422'ye çevirir: uç saat dilimli bir tarih UTC'de 1–9999
    aralığından taşarsa (`OverflowError`) 500 yerine 422 dönsün diye çevrilir (#270).
    """
    try:
        utc = value.astimezone(UTC)
    except OverflowError:
        raise ValueError("Geçersiz tarih.") from None
    if utc.year > MAX_YEAR:
        raise ValueError(f"Tarih {MAX_YEAR} yılından sonra olamaz.")
    return utc.replace(tzinfo=None, microsecond=0)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]
# Saat dilimsiz zaman reddedilir (422): "14:00" hangi saat dilimi olduğu belli değil.
InputDatetime = Annotated[AwareDatetime, AfterValidator(to_naive_utc)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=DESCRIPTION_MAX)]


class ClubRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ClubOut(ClubRef):
    can_manage: bool = Field(
        description="İstek sahibi bu kulüp adına etkinlik açabilir mi (yönetici veya temsilci)."
    )


class EventLocation(BaseModel):
    """Harita işareti için lokasyonun özeti."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    latitude: float
    longitude: float


class EventOut(BaseModel):
    id: int
    title: str
    description: str
    starts_at: UtcDatetime
    ends_at: UtcDatetime
    status: EventStatusValue
    club: ClubRef
    location: EventLocation
    can_manage: bool = Field(description="İstek sahibi bu etkinliği düzenleyip iptal edebilir mi.")
    created_at: UtcDatetime
    updated_at: UtcDatetime


class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    club_id: int = Field(description="Etkinliği düzenleyen kulüp.")
    location_id: int = Field(
        description="`GET /locations` listesinden bir nokta; serbest koordinat yoktur (UC-11)."
    )
    title: Title
    description: Description = ""
    starts_at: InputDatetime = Field(description="Saat dilimli ISO 8601 (ör. `...+03:00`).")
    ends_at: InputDatetime = Field(
        description="Başlangıçtan sonra olmalı; değilse 422 `EVENT_ENDS_BEFORE_START`."
    )


class EventUpdate(BaseModel):
    """Yalnızca gönderilen alanlar değişir. Kulüp değiştirilemez."""

    model_config = ConfigDict(extra="forbid")

    location_id: int | None = None
    title: Title | None = None
    description: Description | None = None
    starts_at: InputDatetime | None = None
    ends_at: InputDatetime | None = None

    @model_validator(mode="after")
    def _no_explicit_nulls(self) -> Self:
        nulls = [name for name in self.model_fields_set if getattr(self, name) is None]
        if nulls:
            raise ValueError(f"Boş bırakılamaz: {', '.join(sorted(nulls))}")
        return self
