"""T-05.1 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from .models import BODY_MAX, DESCRIPTION_MAX, NAME_MAX

VisibilityValue = Literal["public", "private"]
MyStatus = Literal["owner", "member", "invited", "requested", "removed", "none"]


class GroupUserOut(BaseModel):
    id: int
    full_name: str


class GroupCreate(BaseModel):
    community_id: int
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX)
    ] = Field(examples=["Final çalışması"])
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=DESCRIPTION_MAX)
    ] = Field(default="", examples=["Salı ve perşembe 18.00, kütüphane."])
    visibility: VisibilityValue = Field(
        description="`public`: topluluk üyeleri doğrudan katılır. `private`: katılma isteği "
        "ya da davetle (FR-19)."
    )


class GroupOut(BaseModel):
    """Çalışma grubu ve isteği yapan kullanıcının ilişkisi."""

    id: int
    community_id: int
    name: str
    description: str
    visibility: VisibilityValue
    owner: GroupUserOut
    member_count: int
    my_status: MyStatus = Field(
        description=(
            "`invited`: bekleyen davetim var. `requested`: bekleyen katılma isteğim var. "
            "`removed`: sahip beni çıkardı; ancak davetle (özel grupta istekle de) dönebilirim."
        )
    )
    created_at: datetime


class GroupMemberOut(BaseModel):
    user: GroupUserOut
    joined_at: datetime


class GroupJoinRequestOut(BaseModel):
    user: GroupUserOut
    created_at: datetime


class GroupInvitationCreate(BaseModel):
    user_id: int = Field(description="Davet edilen; topluluğun üyesi olmalı (UC-07 E1).")


class GroupOwnerUpdate(BaseModel):
    user_id: int = Field(description="Yeni sahip; grubun ve topluluğun üyesi olmalı (#108).")


class GroupInvitationOut(BaseModel):
    """Bekleyen davetim (FR-20)."""

    group: GroupOut
    invited_by: GroupUserOut
    created_at: datetime


class GroupMessageCreate(BaseModel):
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=BODY_MAX)
    ] = Field(examples=["Yarın 14.00'te kütüphanede miyiz?"])


class GroupMessageOut(BaseModel):
    """Grubun başlığındaki mesaj (FR-21). Kaldırılmışsa `is_removed` ve `body` boş (FR-42)."""

    id: int
    group_id: int
    body: str | None
    author: GroupUserOut
    created_at: datetime
    updated_at: datetime
    is_removed: bool


class GroupMessagePage(BaseModel):
    """Mesaj sayfası (ADR-0009 §1).

    - `since` olmadan: en yeni mesajlar (eskiden yeniye), daha eskiler için `next_cursor`.
    - `cursor` ile: daha eski mesajlar; `next_since` boş.
    - `since` ile: o andan sonra eklenen veya değişen mesajlar, eskiden yeniye.

    İstemci mesajları `id` ile günceller: yeni ya da değişen bir mesaj, bir sonraki çağrıda
    tekrar gelebilir.
    """

    items: list[GroupMessageOut]
    next_cursor: str | None = None
    next_since: str | None = Field(
        default=None, description="Bir sonraki polling çağrısında `since` olarak gönderilir."
    )
