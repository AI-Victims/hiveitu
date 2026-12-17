"""#31 profil istek ve yanıt şemaları (FR-38, FR-48)."""

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.modules.badges.public import BadgeOut
from app.modules.listings.public import ListingSummaryOut


class ProfileCommunityOut(BaseModel):
    id: int
    code: str
    name: str


class ProfileOut(BaseModel):
    id: int
    full_name: str
    hide_location_badges: bool = Field(
        description="Kullanıcı lokasyon rozetlerini gizledi (FR-48): `badges` başkalarına "
        "yalnızca aktivite rozetlerini içerir; kullanıcının kendisine hepsi döner."
    )
    badges: list[BadgeOut] = Field(
        description="Kazanılan rozetler: önce lokasyon (lokasyon sırasıyla), sonra aktivite "
        "(eşik sırasıyla)."
    )
    communities: list[ProfileCommunityOut] = Field(
        description="Üyesi olduğu topluluklar, ad sırasıyla."
    )
    active_listings: list[ListingSummaryOut] = Field(
        description="Açtığı, iptal edilmemiş, kaldırılmamış ve başlamamış ilanlar; en yakın önce."
    )


class ProfileSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hide_location_badges: StrictBool


class ProfileSettingsOut(BaseModel):
    hide_location_badges: bool
