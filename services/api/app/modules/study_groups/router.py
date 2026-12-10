"""T-05.1 uçları: çalışma grupları (FR-18), katılma ve katılma istekleri (FR-19), davetler ve
üye çıkarma (FR-20), grubun başlığı ve `since` polling'i (FR-21, ADR-0009)."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user, require_roles
from app.modules.users.public import Role

from . import service
from .schemas import (
    GroupCreate,
    GroupInvitationCreate,
    GroupInvitationOut,
    GroupJoinRequestOut,
    GroupMemberOut,
    GroupMessageCreate,
    GroupMessageOut,
    GroupMessagePage,
    GroupOut,
    GroupOwnerUpdate,
)

router = APIRouter(prefix="/study-groups", tags=["study_groups"])

_students = require_roles(Role.STUDENT)
_NO_CONTENT = {"status_code": status.HTTP_204_NO_CONTENT, "response_class": Response}


@router.get(
    "",
    response_model=Page[GroupOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Topluluğun çalışma grupları (en yeni üstte)",
    description="Açık ve özel gruplar; yalnızca topluluk üyeleri (FR-09).",
)
def list_groups(
    community_id: int = Query(description="Topluluk"),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[GroupOut]:
    page = service.list_groups(db, user, community_id, params)
    return Page[GroupOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "",
    response_model=GroupOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 422),
    summary="Çalışma grubu aç",
    description="Topluluk üyesi açar ve sahibi olur (FR-18).",
)
def create_group(
    payload: GroupCreate, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> GroupOut:
    return service.create_group(db, user, payload)


# Sabit yollar `/{group_id}`'den ÖNCE tanımlanmalı.
@router.get(
    "/mine",
    response_model=Page[GroupOut],
    responses=error_responses(400, 401, 422),
    summary="Üyesi olduğum gruplar",
)
def list_my_groups(
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[GroupOut]:
    page = service.list_my_groups(db, user, params)
    return Page[GroupOut](items=page.items, next_cursor=page.next_cursor)


@router.get(
    "/invitations",
    response_model=Page[GroupInvitationOut],
    responses=error_responses(400, 401, 422),
    summary="Bekleyen davetlerim",
    description="Çalışma grupları sayfasında gösterilir (FR-20).",
)
def list_my_invitations(
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[GroupInvitationOut]:
    page = service.list_my_invitations(db, user, params)
    return Page[GroupInvitationOut](items=page.items, next_cursor=page.next_cursor)


@router.get(
    "/{group_id}",
    response_model=GroupOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Çalışma grubu",
)
def get_group(
    group_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> GroupOut:
    return service.get_group(db, user, group_id)


@router.put(
    "/{group_id}/membership",
    response_model=GroupOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Açık gruba katıl",
    description=(
        "Özel grupta `403 GROUP_PRIVATE`: katılma isteği gönderilir (FR-19). Sahibin çıkardığı "
        "kullanıcı `403 REMOVED_FROM_GROUP` alır; ancak sahibin davetiyle dönebilir (FR-20)."
    ),
)
def join_group(
    group_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> GroupOut:
    return service.join(db, user, group_id)


@router.delete(
    "/{group_id}/membership",
    **_NO_CONTENT,
    responses=error_responses(401, 404, 409, 422),
    summary="Gruptan ayrıl",
    description="Sahip ayrılamaz (`409 OWNER_CANNOT_LEAVE`).",
)
def leave_group(
    group_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    service.leave(db, user, group_id)


@router.get(
    "/{group_id}/members",
    response_model=Page[GroupMemberOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Grubun üyeleri",
    description="Yalnızca grubun üyeleri.",
)
def list_members(
    group_id: int,
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[GroupMemberOut]:
    page = service.list_members(db, user, group_id, params)
    return Page[GroupMemberOut](items=page.items, next_cursor=page.next_cursor)


@router.delete(
    "/{group_id}/members/{user_id}",
    **_NO_CONTENT,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Üyeyi çıkar (sahip)",
    description=(
        "Çıkarılan üye grubun başlığına erişimi kaybeder ve açık gruba kendisi geri katılamaz "
        "(`my_status: removed`); davetini kabul edince ya da sahip isteğini onaylayınca döner "
        "(FR-20)."
    ),
)
def remove_member(
    group_id: int,
    user_id: int,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> None:
    service.remove_member(db, user, group_id, user_id)


@router.put(
    "/{group_id}/owner",
    response_model=GroupOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Sahipliği devret (sahip)",
    description=(
        "Sahiplik grubun bir üyesine geçer; eski sahip üye olarak kalır ve gruptan ayrılabilir. "
        "Yeni sahip topluluğun (`422 NOT_COMMUNITY_MEMBER`) ve grubun "
        "(`422 TARGET_NOT_GROUP_MEMBER`) üyesi olmalı. Kendine devir bir şey değiştirmez. "
        "Topluluktan ayrılan sahip önce topluluğa geri katılır (#108)."
    ),
)
def transfer_ownership(
    group_id: int,
    payload: GroupOwnerUpdate,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> GroupOut:
    return service.transfer_ownership(db, user, group_id, payload.user_id)


@router.post(
    "/{group_id}/join-requests",
    **_NO_CONTENT,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Özel gruba katılma isteği gönder",
)
def request_to_join(
    group_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> None:
    service.request_to_join(db, user, group_id)


@router.get(
    "/{group_id}/join-requests",
    response_model=Page[GroupJoinRequestOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Bekleyen katılma istekleri (sahip)",
)
def list_join_requests(
    group_id: int,
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[GroupJoinRequestOut]:
    page = service.list_join_requests(db, user, group_id, params)
    return Page[GroupJoinRequestOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "/{group_id}/join-requests/{user_id}/accept",
    **_NO_CONTENT,
    responses=error_responses(401, 403, 404, 422),
    summary="Katılma isteğini onayla (sahip)",
)
def accept_join_request(
    group_id: int,
    user_id: int,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> None:
    service.decide_join_request(db, user, group_id, user_id, accept=True)


@router.post(
    "/{group_id}/join-requests/{user_id}/reject",
    **_NO_CONTENT,
    responses=error_responses(401, 403, 404, 422),
    summary="Katılma isteğini reddet (sahip)",
)
def reject_join_request(
    group_id: int,
    user_id: int,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> None:
    service.decide_join_request(db, user, group_id, user_id, accept=False)


@router.post(
    "/{group_id}/invitations",
    **_NO_CONTENT,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Topluluk üyesini davet et (sahip)",
    description="Topluluk üyesi olmayan: `422 NOT_COMMUNITY_MEMBER` (UC-07 E1).",
)
def invite(
    group_id: int,
    payload: GroupInvitationCreate,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> None:
    service.invite(db, user, group_id, payload.user_id)


@router.post(
    "/{group_id}/invitation/accept",
    **_NO_CONTENT,
    responses=error_responses(401, 403, 404, 422),
    summary="Daveti kabul et",
)
def accept_invitation(
    group_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> None:
    service.answer_invitation(db, user, group_id, accept=True)


@router.post(
    "/{group_id}/invitation/decline",
    **_NO_CONTENT,
    responses=error_responses(401, 403, 404, 422),
    summary="Daveti reddet",
)
def decline_invitation(
    group_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    service.answer_invitation(db, user, group_id, accept=False)


@router.get(
    "/{group_id}/messages",
    response_model=GroupMessagePage,
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Grubun başlığı ve polling",
    description=(
        "Yalnızca grubun üyeleri (FR-21). `since` olmadan en yeni mesajları (eskiden yeniye) ve "
        "`next_since`'i döner; daha eski mesajlar `cursor` ile. Başlık açıkken her 5 saniyede "
        "bir `since=<next_since>` ile çağrılır: o andan sonra eklenen veya değişen (kaldırılan "
        "dahil) mesajlar gelir. Yeni bir mesaj bir sonraki çağrıda tekrar gelebilir; istemci "
        "mesajları `id` ile günceller (ADR-0009)."
    ),
)
def list_messages(
    group_id: int,
    since: str | None = Query(
        default=None, description="Önceki yanıttaki `next_since`. `cursor` ile birlikte verilmez."
    ),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GroupMessagePage:
    return service.list_messages(db, user, group_id, params, since)


@router.post(
    "/{group_id}/messages",
    response_model=GroupMessageOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 422),
    summary="Grubun başlığına yaz",
)
def post_message(
    group_id: int,
    payload: GroupMessageCreate,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> GroupMessageOut:
    return service.post_message(db, user, group_id, payload)
