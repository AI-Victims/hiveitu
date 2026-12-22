"""T-03.1 uçları: topluluk ve üyelik (FR-09), moderatör ataması, duyurular (FR-10),
başlıklar (FR-11), yorumlar ve `since` polling'i (FR-12, ADR-0009)."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user, require_roles
from app.modules.moderation.public import ItemType, check_and_flag_content
from app.modules.users.public import Role

from . import service
from .schemas import (
    AnnouncementCreate,
    AnnouncementOut,
    CommentCreate,
    CommentOut,
    CommentPage,
    CommunityMemberOut,
    CommunityOut,
    ThreadCreate,
    ThreadOut,
)

router = APIRouter(prefix="/communities", tags=["communities"])

_students = require_roles(Role.STUDENT)
_admins = require_roles(Role.ADMIN)


def _check_later(
    db: Session, background_tasks: BackgroundTasks, item_type: ItemType, item_id: int
) -> None:
    """Yeni içeriğin AI kontrolünü yanıttan sonraya bırakır (FR-41, ADR-0013 §1)."""
    # FastAPI isteğin oturumunu ancak arka plan görevi bitince kapatır. Yanıt için yapılan son
    # okumanın transaction'ı burada bitmezse her gönderi, AI çağrısı boyunca bir bağlantı tutar.
    db.commit()
    background_tasks.add_task(check_and_flag_content, item_type, item_id)


# Sabit yollar `/{community_id}`'den ÖNCE tanımlanmalı.
@router.get(
    "/mine",
    response_model=Page[CommunityOut],
    responses=error_responses(400, 401, 422),
    summary="Üyesi olduğum topluluklar",
)
def list_my_communities(
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[CommunityOut]:
    page = service.list_my_communities(db, user, params)
    return Page[CommunityOut](items=page.items, next_cursor=page.next_cursor)


@router.get(
    "/threads/{thread_id}",
    response_model=ThreadOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Başlık",
    description="Yalnızca üyeler, topluluğun moderatörleri ve adminler.",
)
def get_thread(
    thread_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> ThreadOut:
    return service.get_thread(db, user, thread_id)


@router.get(
    "/threads/{thread_id}/comments",
    response_model=CommentPage,
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Başlığın yorumları ve polling",
    description=(
        "`since` olmadan en yeni yorumları (eskiden yeniye) ve `next_since`'i döner; daha eski "
        "yorumlar `cursor` ile. Başlık açıkken her 5 saniyede bir `since=<next_since>` ile "
        "çağrılır: o andan sonra eklenen veya değişen (kaldırılan dahil) yorumlar gelir. "
        "Yeni bir yorum bir sonraki çağrıda tekrar gelebilir; istemci yorumları `id` ile "
        "günceller (ADR-0009)."
    ),
)
def list_comments(
    thread_id: int,
    since: str | None = Query(
        default=None, description="Önceki yanıttaki `next_since`. `cursor` ile birlikte verilmez."
    ),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CommentPage:
    return service.list_comments(db, user, thread_id, params, since)


@router.post(
    "/threads/{thread_id}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Yorum yaz",
)
def create_comment(
    thread_id: int,
    payload: CommentCreate,
    background_tasks: BackgroundTasks,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CommentOut:
    comment = service.create_comment(db, user, thread_id, payload)
    _check_later(db, background_tasks, ItemType.COMMENT, comment.id)
    return comment


@router.get(
    "/courses/{course_id}",
    response_model=CommunityOut,
    responses=error_responses(401, 404, 422),
    summary="Dersin topluluğu",
    description="Katalogdaki aktif bir dersin topluluğu ilk erişimde oluşturulur.",
)
def get_course_community(
    course_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> CommunityOut:
    return service.get_or_create_for_course(db, user, course_id)


@router.get(
    "/{community_id}",
    response_model=CommunityOut,
    responses=error_responses(401, 404, 422),
    summary="Topluluk",
)
def get_community(
    community_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> CommunityOut:
    return service.get_community(db, user, community_id)


@router.put(
    "/{community_id}/membership",
    response_model=CommunityOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Topluluğa katıl",
)
def join_community(
    community_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> CommunityOut:
    return service.join(db, user, community_id)


@router.delete(
    "/{community_id}/membership",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 404, 422),
    summary="Topluluktan ayrıl",
)
def leave_community(
    community_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    service.leave(db, user, community_id)


@router.get(
    "/{community_id}/announcements",
    response_model=Page[AnnouncementOut],
    responses=error_responses(400, 401, 404, 422),
    summary="Topluluğun duyuruları (sabitlenenler önce, en yeni üstte)",
)
def list_announcements(
    community_id: int,
    params: CursorParams = Depends(),
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[AnnouncementOut]:
    page = service.list_announcements(db, community_id, params)
    return Page[AnnouncementOut](items=page.items, next_cursor=page.next_cursor)


@router.get(
    "/{community_id}/members",
    response_model=Page[CommunityMemberOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Topluluğun üyeleri (ada göre, aranabilir)",
    description="Yalnızca üyeler, topluluğun moderatörleri ve adminler. Üye olmayan "
    "moderatörler burada yer almaz; onlar için `/moderators`.",
)
def list_members(
    community_id: int,
    q: str | None = Query(
        default=None, max_length=100, description="Adda geçen metin (büyük/küçük harf duyarsız)."
    ),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[CommunityMemberOut]:
    page = service.list_members(db, user, community_id, params, q)
    return Page[CommunityMemberOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "/{community_id}/announcements",
    response_model=AnnouncementOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 422),
    summary="Duyuru yayımla",
    description="Yalnızca bu topluluğun moderatörü veya admin.",
)
def publish_announcement(
    community_id: int,
    payload: AnnouncementCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnnouncementOut:
    return service.publish_announcement(db, user, community_id, payload)


@router.put(
    "/{community_id}/announcements/{announcement_id}/pin",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Duyuruyu sabitle",
    description="Yalnızca bu topluluğun moderatörü veya admin. Topluluk başına en fazla 3 (`409"
    " PIN_LIMIT_REACHED`). Zaten sabitse bir şey değişmez.",
)
def pin_announcement(
    community_id: int,
    announcement_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    service.pin_announcement(db, user, community_id, announcement_id)


@router.delete(
    "/{community_id}/announcements/{announcement_id}/pin",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 422),
    summary="Duyurunun sabitlemesini kaldır",
    description="Yalnızca bu topluluğun moderatörü veya admin. Sabit değilse bir şey değişmez.",
)
def unpin_announcement(
    community_id: int,
    announcement_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    service.unpin_announcement(db, user, community_id, announcement_id)


@router.put(
    "/{community_id}/threads/{thread_id}/pin",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Başlığı sabitle",
    description="Yalnızca bu topluluğun moderatörü veya admin. Topluluk başına en fazla 3 (`409"
    " PIN_LIMIT_REACHED`); kaldırılmış başlık sabitlenemez (`409 THREAD_REMOVED`). "
    "Zaten sabitse bir şey değişmez.",
)
def pin_thread(
    community_id: int,
    thread_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    service.pin_thread(db, user, community_id, thread_id)


@router.delete(
    "/{community_id}/threads/{thread_id}/pin",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 422),
    summary="Başlığın sabitlemesini kaldır",
    description="Yalnızca bu topluluğun moderatörü veya admin. Sabit değilse bir şey değişmez.",
)
def unpin_thread(
    community_id: int,
    thread_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    service.unpin_thread(db, user, community_id, thread_id)


@router.get(
    "/{community_id}/moderators",
    response_model=Page[CommunityMemberOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Topluluğun moderatörleri (ada göre)",
    description="Yalnızca üyeler, topluluğun moderatörleri ve adminler. Topluluğa üye olmayan "
    "moderatörler de listelenir; `is_moderator` her öğede doğrudur.",
)
def list_moderators(
    community_id: int,
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[CommunityMemberOut]:
    page = service.list_moderators(db, user, community_id, params)
    return Page[CommunityMemberOut](items=page.items, next_cursor=page.next_cursor)


@router.put(
    "/{community_id}/moderators/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Moderatör ata (admin)",
    description="Kullanıcının `community_moderator` rolü yoksa rol de verilir; rol başka "
    "topluluklardaki eski atamaları da yeniden etkin yapar. E-postası doğrulanmamış hesap "
    "atanamaz (`409 USER_NOT_VERIFIED`).",
)
def assign_moderator(
    community_id: int,
    user_id: int,
    admin: CurrentUser = Depends(_admins),
    db: Session = Depends(get_db),
) -> None:
    service.assign_moderator(db, admin.id, community_id, user_id)


@router.delete(
    "/{community_id}/moderators/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 422),
    summary="Moderatör atamasını kaldır (admin)",
    description="Kullanıcının `community_moderator` rolü kalır.",
)
def remove_moderator(
    community_id: int,
    user_id: int,
    _admin: CurrentUser = Depends(_admins),
    db: Session = Depends(get_db),
) -> None:
    service.remove_moderator(db, community_id, user_id)


@router.get(
    "/{community_id}/threads",
    response_model=Page[ThreadOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Topluluğun başlıkları (sabitlenenler önce, son etkinlik üstte)",
    description="Yalnızca üyeler, topluluğun moderatörleri ve adminler.",
)
def list_threads(
    community_id: int,
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[ThreadOut]:
    page = service.list_threads(db, user, community_id, params)
    return Page[ThreadOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "/{community_id}/threads",
    response_model=ThreadOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 422),
    summary="Başlık aç",
)
def create_thread(
    community_id: int,
    payload: ThreadCreate,
    background_tasks: BackgroundTasks,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ThreadOut:
    thread = service.create_thread(db, user, community_id, payload)
    _check_later(db, background_tasks, ItemType.THREAD, thread.id)
    return thread
