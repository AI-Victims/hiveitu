"""T-08.1 kampüs lokasyonları: harita ve etkinlik formundaki nokta listesi (FR-31, FR-45)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import service
from .schemas import LocationOut

router = APIRouter(prefix="/locations", tags=["locations"])


@router.get(
    "",
    response_model=Page[LocationOut],
    responses=error_responses(400, 401, 422),
    summary="Kampüs lokasyonları",
    description="Kaldırılmamış noktalar, `id` sırasıyla. Etkinlik yalnızca bu noktalardan birinde "
    "açılabilir; serbest koordinat yoktur (UC-11).",
)
def list_locations(
    params: CursorParams = Depends(),
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[LocationOut]:
    page = service.list_locations(db, params)
    return Page[LocationOut](items=page.items, next_cursor=page.next_cursor)


@router.get(
    "/{location_id}",
    response_model=LocationOut,
    responses=error_responses(401, 404, 422),
    summary="Kampüs lokasyonu",
    description="Kaldırılmış veya olmayan nokta: 404 `LOCATION_NOT_FOUND`.",
)
def get_location(
    location_id: int,
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LocationOut:
    return service.require_location(db, location_id)
