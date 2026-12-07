"""Bildirim merkezi uçları (T-10.1, FR-37, UC-14, ADR-0009 §2.3).

Giriş yapmış her kullanıcı yalnızca kendi bildirimlerini görür ve okundu yapar.
"""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import schemas, service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get(
    "",
    response_model=Page[schemas.NotificationOut],
    responses=error_responses(400, 401, 422),
)
def list_notifications(
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[schemas.NotificationOut]:
    """Bildirimlerim, en yeni önce; `is_read` okunmamışları işaretler (FR-37)."""
    page = service.list_notifications(db, user_id=user.id, params=params)
    return Page[schemas.NotificationOut](
        items=[
            schemas.NotificationOut.model_validate(
                {
                    "id": n.id,
                    "event_type": n.event_type,
                    "target_type": n.target_type,
                    "target_id": n.target_id,
                    "target_title": n.target_title,
                    "actor": n.actor,
                    "created_at": n.created_at,
                    "is_read": n.read_at is not None,
                }
            )
            for n in page.items
        ],
        next_cursor=page.next_cursor,
    )


@router.get("/unread-count", response_model=schemas.UnreadCount, responses=error_responses(401))
def get_unread_count(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> schemas.UnreadCount:
    """Okunmamış bildirim sayısı. İstemciler ön plandayken 30 sn'de bir sorar (ADR-0009 §2.3)."""
    return schemas.UnreadCount(count=service.count_unread(db, user_id=user.id))


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401))
def mark_all_notifications_read(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    """Tüm bildirimlerimi okundu yap (UC-14 A1)."""
    service.mark_all_read(db, user_id=user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{notification_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 404, 422),
)
def mark_notification_read(
    notification_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Bir bildirimi okundu yap; tekrar çağrı zararsız. Başkasının bildirimi `404`."""
    service.mark_read(db, user_id=user.id, notification_id=notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
