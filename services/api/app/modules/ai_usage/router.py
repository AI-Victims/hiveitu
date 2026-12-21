"""`GET /api/v1/ai-usage/me`: giriş yapmış kullanıcının bugünkü kalan AI hakkı (#403)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import service
from .schemas import DailyQuotaOut

router = APIRouter(prefix="/ai-usage", tags=["ai_usage"])


@router.get(
    "/me",
    response_model=DailyQuotaOut,
    responses=error_responses(401),
    summary="Bugünkü kalan AI hakkım",
    description=(
        "Slayt cevabı ve dilekçe taslağının ortak günlük hakkı. Sınır kontrolüyle aynı hesap "
        "kullanılır. Sınır yoksa ya da kullanıcı yöneticiyse `limit` ve `remaining` `null`'dır."
    ),
)
def get_my_daily_quota(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> DailyQuotaOut:
    quota = service.user_daily_quota(db, user.id, user.roles)
    return DailyQuotaOut(
        limit=quota.limit, used=quota.used, remaining=quota.remaining, resets_at=quota.resets_at
    )
