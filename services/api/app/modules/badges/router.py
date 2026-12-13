"""T-09.1 kampüs rozet oyunu: check-in ve rozet koleksiyonu (FR-33, FR-34; ADR-0010)."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import service
from .schemas import BadgeCollectionOut, CheckInIn, CheckInOut

router = APIRouter(tags=["badges"])


@router.post(
    "/checkins",
    response_model=CheckInOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {
            "model": CheckInOut,
            "description": "Bugün bu lokasyonda zaten check-in yapılmış: yeni kayıt ve rozet yok.",
        },
        **error_responses(401, 403, 404, 422),
    },
    summary="Kampüs lokasyonunda check-in",
    description="Cihazın o anki konumu lokasyonun yarıçapı içindeyse check-in yapılır ve "
    "rozetler verilir. Konum saklanmaz ve loglanmaz (NFR-10). Yarıçap dışı: 422 "
    "`OUTSIDE_CHECKIN_RADIUS`, `details.distance_m` (10 m'ye yuvarlanmış) ve "
    "`details.checkin_radius_m`. Kaldırılmış veya olmayan lokasyon: 404 `LOCATION_NOT_FOUND`. "
    "Demo modu (FR-35): admin'in işaretlediği demo hesabı `latitude` ve `longitude` göndermeden "
    "check-in yapar; mesafe kontrolü atlanır, check-in ve kazanılan rozetler `is_demo` ile "
    "kaydedilir. Diğer hesapların konumsuz isteği: 403 `DEMO_MODE_FORBIDDEN`.",
)
def create_checkin(
    payload: CheckInIn,
    response: Response,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CheckInOut:
    result = service.check_in(db, user, payload)
    if result.is_repeat:
        response.status_code = status.HTTP_200_OK
    return result


@router.get(
    "/badges",
    response_model=BadgeCollectionOut,
    responses=error_responses(401),
    summary="Rozet koleksiyonum",
    description="Lokasyon ve aktivite rozetleri, kazanılanların zamanıyla. Aktivite rozetleri "
    "check-in yapılan farklı lokasyon sayısıyla kazanılır (1, 5, 10, 23). `demo_mode`: hesap "
    "konumsuz check-in yapabilir (FR-35).",
)
def get_my_badges(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BadgeCollectionOut:
    return service.badge_collection(db, user.id)
