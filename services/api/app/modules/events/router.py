"""T-08.1 uçları: etkinlik takvimi, harita ve "şu an" (FR-30–FR-32), kulüp listesi (FR-47).

Kulüp oluşturma ve temsilci atama yönetici uçlarıdır ve #34'tedir.
"""

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import service
from .schemas import ClubOut, EventCreate, EventOut, EventUpdate, to_naive_utc

router = APIRouter(tags=["events"])

_WRITE_DOC = (
    "Yönetici her kulüp adına, kulüp temsilcisi yalnızca kendi kulübü adına (403 "
    "`NOT_CLUB_REPRESENTATIVE`). Lokasyon `GET /locations`'tan seçilir (422 `LOCATION_NOT_FOUND`); "
    "bitiş başlangıçtan sonra olmalı (422 `EVENT_ENDS_BEFORE_START`)."
)


@router.get(
    "/events",
    response_model=Page[EventOut],
    responses=error_responses(400, 401, 422),
    summary="Etkinlikler (takvim ve harita)",
    description="İptal edilmemiş etkinlikler, başlangıç sırasıyla. `happening_now=true`: şu an "
    "sürenler (FR-32). `from`/`to`: bu aralıkla kesişenler (takvim); `to`, `from`'dan sonra "
    "olmalı (422 `INVALID_RANGE`). Hiçbiri yoksa henüz bitmemiş olanlar. Saat sunucudan alınır.",
)
def list_events(
    happening_now: bool = Query(default=False, description="Yalnızca şu an sürenler."),
    start: AwareDatetime | None = Query(default=None, alias="from", description="Aralık başı."),
    end: AwareDatetime | None = Query(default=None, alias="to", description="Aralık sonu."),
    location_id: int | None = Query(default=None),
    club_id: int | None = Query(default=None),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[EventOut]:
    page = service.list_events(
        db,
        user,
        params,
        happening_now=happening_now,
        start=None if start is None else to_naive_utc(start),
        end=None if end is None else to_naive_utc(end),
        location_id=location_id,
        club_id=club_id,
    )
    return Page[EventOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "/events",
    response_model=EventOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 422),
    summary="Etkinlik yayımla",
    description=_WRITE_DOC + " Olmayan kulüp: 404 `CLUB_NOT_FOUND`.",
)
def create_event(
    payload: EventCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EventOut:
    return service.create_event(db, user, payload)


@router.get(
    "/events/{event_id}",
    response_model=EventOut,
    responses=error_responses(401, 404, 422),
    summary="Etkinlik",
    description="İptal edilmiş etkinlik de döner (`status: cancelled`).",
)
def get_event(
    event_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EventOut:
    return service.get_event(db, user, event_id)


@router.patch(
    "/events/{event_id}",
    response_model=EventOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Etkinliği düzenle",
    description=_WRITE_DOC + " Yalnızca gönderilen alanlar değişir; kulüp değiştirilemez. "
    "İptal edilmiş etkinlik: 409 `EVENT_CANCELLED`.",
)
def update_event(
    event_id: int,
    payload: EventUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EventOut:
    return service.update_event(db, user, event_id, payload)


@router.post(
    "/events/{event_id}/cancel",
    response_model=EventOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Etkinliği iptal et",
    description="Etkinlik silinmez; listeden ve haritadan kalkar, detayda iptal görünür. "
    "Zaten iptal edilmiş: 409 `EVENT_CANCELLED`.",
)
def cancel_event(
    event_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EventOut:
    return service.cancel_event(db, user, event_id)


@router.get(
    "/clubs",
    response_model=Page[ClubOut],
    responses=error_responses(400, 401, 422),
    summary="Kulüpler",
    description="Ada göre sıralı. `can_manage`: istek sahibi bu kulüp adına etkinlik açabilir "
    "mi; etkinlik formu yalnızca bunları seçtirir (MT-US12-01).",
)
def list_clubs(
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[ClubOut]:
    page = service.list_clubs(db, user, params)
    return Page[ClubOut](items=page.items, next_cursor=page.next_cursor)
