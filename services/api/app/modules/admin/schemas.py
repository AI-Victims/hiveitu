"""T-12.1 istek/yanıt şemaları (#34; FR-43, FR-44, FR-46)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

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
