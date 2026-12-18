"""Admin istek/yanıt şemaları: T-12.1 (#34; FR-43, FR-44, FR-46), T-12.3 (#218; FR-45, FR-47)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.events.public import CLUB_NAME_MAX
from app.modules.locations.public import CODE_MAX, NAME_MAX, LocationCategory
from app.modules.petitions.public import ThresholdSource
from app.modules.users.public import Role, UserStatus

# Gerçek bir eşik bunun çok altındadır; sınır, sütuna sığmayan değeri 500 yerine 422 yapar.
THRESHOLD_MAX = 100_000


class AdminUserOut(BaseModel):
    """Yönetici listesindeki kullanıcı (FR-43)."""

    id: int
    email: str = Field(examples=["ayse@itu.edu.tr"])
    full_name: str
    roles: list[str] = Field(examples=[["community_moderator", "student"]])
    status: UserStatus
    email_verified: bool
    is_demo: bool = Field(description="Demo hesabı: konumsuz check-in yapabilir (FR-35).")


class UserRolesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roles: list[Role] = Field(
        min_length=1, description="Kullanıcının yeni rol kümesi; öncekilerin yerine geçer."
    )


class UserStatusIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: UserStatus


class DemoAccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_demo: bool = Field(strict=True, description="`true`: demo hesabı; `false`: işaret kalkar.")


class CurrentTermIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term_code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = Field(
        examples=["2026-2027-bahar"]
    )


class CurrentTermOut(BaseModel):
    term_code: str = Field(examples=["2026-2027-bahar"])


class PetitionThresholdOut(BaseModel):
    threshold: int | None = Field(
        description="Topluluğun açılması için gereken imza; `null`: belirlenmemiş."
    )
    source: ThresholdSource = Field(
        description="`admin`: yönetici belirledi, `config`: sunucu ayarı, `unset`: yok."
    )


class PetitionThresholdIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: int = Field(ge=1, le=THRESHOLD_MAX)


class PetitionThresholdUpdateOut(PetitionThresholdOut):
    opened_communities: int = Field(
        description="Yeni eşiği zaten geçmiş olduğu için topluluğu şimdi açılan dilekçe sayısı."
    )


# ---------------------------------------------------------------------------
# Kampüs noktaları (FR-45) ve kulüpler (FR-47), #218
# ---------------------------------------------------------------------------
# Seed'deki yarıçaplar 50–120 m. Alt sınır GPS hatasının altında check-in'i imkânsız
# kılmasın, üst sınır yanlış girilmiş bir değerle tüm kampüsü kapsamasın diye (ADR-0010).
RADIUS_MIN = 10
RADIUS_MAX = 500

LocationCode = Annotated[
    str,
    StringConstraints(min_length=1, max_length=CODE_MAX, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$"),
]
LocationName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX)
]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
Radius = Annotated[
    int, Field(ge=RADIUS_MIN, le=RADIUS_MAX, description="Check-in yarıçapı (metre).")
]


class LocationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: LocationCode = Field(
        description="Kalıcı kısa ad: küçük harf, rakam ve tire. Sonradan değiştirilemez.",
        examples=["mustafa-inan-kutuphanesi"],
    )
    name: LocationName
    category: LocationCategory
    latitude: Latitude
    longitude: Longitude
    checkin_radius_m: Radius


class LocationUpdate(BaseModel):
    """Yalnızca gönderilen alanlar değişir. `code` kalıcıdır, gönderilirse 422."""

    model_config = ConfigDict(extra="forbid")

    name: LocationName | None = None
    category: LocationCategory | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    checkin_radius_m: Radius | None = None


class ClubCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=CLUB_NAME_MAX)
    ] = Field(examples=["Satranç Kulübü"])
