"""T-03.1 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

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


class CommunityMemberOut(BaseModel):
    """Topluluk üyesi ya da moderatörü (#297, #407). E-posta ve roller açılmaz."""

    id: int
    full_name: str = Field(examples=["Ayşe Yılmaz"])
    is_moderator: bool = Field(
        description="Bu topluluğa moderatör olarak atanmış ve moderatör rolü var mı."
    )


class AnnouncementCreate(BaseModel):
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
    is_pinned: bool = Field(description="Sabitlenenler listede önce gelir (#424).")


class ThreadCreate(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX)
    ] = Field(examples=["Ödev 2 sorusu"])
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=BODY_MAX)
    ] = Field(examples=["İkinci soruda n kaç olmalı?"])


class ThreadOut(BaseModel):
    """Başlık (FR-11). Moderatör kaldırdıysa `is_removed` ve `title`/`body` boş (FR-42)."""

    id: int
    community_id: int
    title: str | None
    body: str | None
    author: AuthorOut
    created_at: datetime
    last_activity_at: datetime = Field(description="Açılış ya da son yorum zamanı.")
    comment_count: int = Field(description="Kaldırılmamış yorum sayısı.")
    is_removed: bool
    is_pinned: bool = Field(
        description="Sabitlenenler listede önce gelir (#424). Kaldırılan başlıkta `false`."
    )


class CommentCreate(BaseModel):
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=BODY_MAX)
    ] = Field(examples=["Bence n = 10."])


class CommentOut(BaseModel):
    """Yorum (FR-12). Kaldırılmışsa `is_removed` ve `body` boş (FR-42)."""

    id: int
    thread_id: int
    body: str | None = Field(
        description=(
            "Yorum ya da başlığı kaldırıldıysa boş (başlıkta `ThreadOut.is_removed`). Başlık "
            "kaldırıldığında yorumların `updated_at`'i değişmez: polling (`since`) önceden alınan "
            "gövdeleri yeniden göndermez ve kaldırmayı bildirmez. İstemci başlığı da yenilemeli, "
            "`ThreadOut.is_removed` ise yorum listesini gizlemelidir."
        )
    )
    author: AuthorOut
    created_at: datetime
    updated_at: datetime
    is_removed: bool


class CommentPage(BaseModel):
    """Yorum sayfası (ADR-0009 §1).

    - `since` olmadan: en yeni yorumlar (eskiden yeniye), daha eskiler için `next_cursor`.
    - `cursor` ile: daha eski yorumlar; `next_since` boş.
    - `since` ile: o andan sonra eklenen veya değişen yorumlar, eskiden yeniye.

    İstemci yorumları `id` ile günceller: yeni ya da değişen bir yorum, bir sonraki çağrıda
    tekrar gelebilir.
    """

    items: list[CommentOut]
    next_cursor: str | None = None
    next_since: str | None = Field(
        default=None, description="Bir sonraki polling çağrısında `since` olarak gönderilir."
    )
