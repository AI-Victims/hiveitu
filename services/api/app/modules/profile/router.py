"""#31 profil uçları (FR-38, FR-48; ADR-0010 §5)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import service
from .schemas import ProfileOut, ProfileSettingsIn, ProfileSettingsOut

router = APIRouter(prefix="/profiles", tags=["profile"])


@router.get(
    "/me/settings",
    response_model=ProfileSettingsOut,
    responses=error_responses(401),
    summary="Profil ayarlarım",
)
def get_my_settings(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> ProfileSettingsOut:
    return service.get_settings(db, user)


@router.put(
    "/me/settings",
    response_model=ProfileSettingsOut,
    responses=error_responses(401, 422),
    summary="Profil ayarlarımı değiştir",
    description="`hide_location_badges`: lokasyon rozetlerim profilimde başkalarına "
    "gösterilmesin (FR-48). Aktivite rozetleri her zaman görünür.",
)
def update_my_settings(
    payload: ProfileSettingsIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileSettingsOut:
    return service.update_settings(db, user, payload)


@router.get(
    "/{user_id}",
    response_model=ProfileOut,
    responses=error_responses(401, 404),
    summary="Kullanıcı profili",
    description="Rozetler, topluluklar ve aktif ilanlar; giriş yapmış her kullanıcı görebilir "
    "(FR-38). Kullanıcı lokasyon rozetlerini gizlediyse bunlar yalnızca kendisine döner "
    "(FR-48). Olmayan, askıya alınmış veya e-postasını doğrulamamış hesap: 404 "
    "`USER_NOT_FOUND`.",
)
def get_profile(
    user_id: int,
    viewer: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    return service.get_profile(db, viewer, user_id)
