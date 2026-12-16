"""T-07.1 istek ve yanıt şemaları (FR-28, FR-29).

İstek şemaları `extra="forbid"`: kitap PDF'i, ödeme ya da dosya alanı gönderilirse 422 döner
(issue #23, kabul kriteri 5).
"""

from datetime import UTC, datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from .models import (
    CAPACITY_MAX,
    CAPACITY_MIN,
    DESCRIPTION_MAX,
    PLACE_MAX,
    TITLE_MAX,
    ListingCategory,
    ListingStatus,
)


def _as_utc(value: datetime) -> datetime:
    """MySQL DATETIME saat dilimsiz döner; değer UTC'dir. Yanıtta `Z` ile gösterilir."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# Ürün kararı (#270): UTC'ye çevrilmiş zaman 2100 yılından sonra olamaz.
MAX_YEAR = 2100


def _to_naive_utc(value: datetime) -> datetime:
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
# Saat dilimsiz zaman reddedilir (422): "21:00" hangi saat dilimi olduğu belli değil.
InputDatetime = Annotated[AwareDatetime, AfterValidator(_to_naive_utc)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=DESCRIPTION_MAX)]
Place = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=PLACE_MAX)]
Capacity = Annotated[
    int,
    Field(
        ge=CAPACITY_MIN,
        le=CAPACITY_MAX,
        description="Katılabilecek kişi sayısı; ilanı açan kişi dahil değil.",
    ),
]


class ListingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: ListingCategory
    title: Title
    description: Description = ""
    place: Place = Field(description="Serbest metin (ör. halı saha, kafe).")
    starts_at: InputDatetime = Field(
        description="Saat dilimli ISO 8601. Gelecekte olmalı; değilse 422 `LISTING_IN_PAST`."
    )
    capacity: Capacity


class ListingUpdate(BaseModel):
    """Yalnızca gönderilen alanlar değişir."""

    model_config = ConfigDict(extra="forbid")

    category: ListingCategory | None = None
    title: Title | None = None
    description: Description | None = None
    place: Place | None = None
    starts_at: InputDatetime | None = None
    capacity: Capacity | None = Field(
        default=None,
        description="Katılımcı sayısının altına inemez (409 `CAPACITY_BELOW_PARTICIPANTS`).",
    )

    @model_validator(mode="after")
    def _no_explicit_nulls(self) -> Self:
        nulls = [name for name in self.model_fields_set if getattr(self, name) is None]
        if nulls:
            raise ValueError(f"Boş bırakılamaz: {', '.join(sorted(nulls))}")
        return self


class ListingSummaryOut(BaseModel):
    """Profilde (#31, FR-38) kullanıcının açtığı aktif ilanın kısa hali."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    category: ListingCategory
    title: str
    place: str
    starts_at: UtcDatetime
    capacity: int
    participant_count: int


class ListingUserOut(BaseModel):
    id: int
    full_name: str


class ListingOut(BaseModel):
    id: int
    category: ListingCategory
    title: str = Field(description="Moderatör kaldırdıysa (`is_removed`) boş.")
    description: str = Field(description="Moderatör kaldırdıysa boş.")
    place: str = Field(description="Moderatör kaldırdıysa boş.")
    starts_at: UtcDatetime
    capacity: int
    participant_count: int
    status: ListingStatus
    is_removed: bool = Field(description="Moderatör kaldırdı (FR-42).")
    author: ListingUserOut
    can_manage: bool = Field(description="İstek sahibi ilanı açan kişi mi (düzenler, iptal eder).")
    is_participant: bool
    participants: list[ListingUserOut] | None = Field(
        description=(
            "Yalnızca ilanı açan kişiye ve katılımcılara, ilan detayında. Listede ve diğerlerine "
            "boş (null); sayı `participant_count`'ta."
        )
    )
    created_at: UtcDatetime
    updated_at: UtcDatetime
