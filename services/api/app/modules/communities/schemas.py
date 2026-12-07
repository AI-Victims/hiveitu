"""T-03.1 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .models import BODY_MAX, TITLE_MAX


class CommunityOut(BaseModel):
    """Topluluk ve isteği yapan kullanıcının ilişkisi (FR-09)."""

    id: int
    course_id: int | None = Field(description="Açılmayan dersin topluluğunda (FR-17) boştur.")
    code: str = Field(examples=["BLG 101E"])
    name: str = Field(examples=["Bilgisayar Mühendisliğine Giriş"])
    member_count: int
    is_member: bool
    can_moderate: bool = Field(
        description="Duyuru yayımlayabilir mi (bu topluluğun moderatörü veya admin)."
    )


class AuthorOut(BaseModel):
    id: int
    full_name: str


class AnnouncementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX)
    ] = Field(examples=["Ara sınav tarihi"])
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=BODY_MAX)
    ] = Field(examples=["Ara sınav 20 Aralık'ta 10.00'da."])


class AnnouncementOut(BaseModel):
    id: int
    community_id: int
    title: str
    body: str
    author: AuthorOut
    created_at: datetime
