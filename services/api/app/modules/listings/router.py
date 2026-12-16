"""T-07.1 uçları: sosyal ilanlar (FR-28), katılma ve ayrılma (FR-29).

Okumak için giriş yeterlidir; ilan açmak, düzenlemek, iptal etmek, katılmak ve ayrılmak öğrenci
rolü ister.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user, require_roles
from app.modules.moderation.public import ItemType, check_and_flag_content
from app.modules.users.public import Role

from . import service
from .models import ListingCategory
from .schemas import ListingCreate, ListingOut, ListingUpdate

router = APIRouter(prefix="/listings", tags=["listings"])

_students = require_roles(Role.STUDENT)


def _check_later(db: Session, background_tasks: BackgroundTasks, listing_id: int) -> None:
    """İlanın AI kontrolünü yanıttan sonraya bırakır (FR-41, ADR-0013 §1)."""
    # FastAPI isteğin oturumunu ancak arka plan görevi bitince kapatır: yanıt için yapılan son
    # okumanın transaction'ı burada bitmezse AI çağrısı boyunca bir bağlantı tutulur.
    db.commit()
    background_tasks.add_task(check_and_flag_content, ItemType.LISTING, listing_id)


@router.get(
    "",
    response_model=Page[ListingOut],
    responses=error_responses(400, 401, 422),
    summary="Başlamamış ilanlar (en yakın önce)",
    description=(
        "İptal edilenler `status: cancelled` ile listede kalır; moderatörün kaldırdıkları yer "
        "almaz. Katılımcı isimleri listede gösterilmez."
    ),
)
def list_listings(
    category: ListingCategory | None = Query(default=None, description="Kategori süzgeci"),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[ListingOut]:
    page = service.list_listings(db, user, params, category=category)
    return Page[ListingOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "",
    response_model=ListingOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 422),
    summary="İlan aç",
    description="Zaman gelecekte olmalı (422 `LISTING_IN_PAST`). Açan kişi kapasiteye dahil değil.",
)
def create_listing(
    payload: ListingCreate,
    background_tasks: BackgroundTasks,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> ListingOut:
    listing = service.create_listing(db, user, payload)
    _check_later(db, background_tasks, listing.id)
    return listing


@router.get(
    "/{listing_id}",
    response_model=ListingOut,
    responses=error_responses(401, 404, 422),
    summary="İlan detayı",
    description="Başlamış, iptal edilmiş ya da kaldırılmış ilan da açılır.",
)
def get_listing(
    listing_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> ListingOut:
    return service.get_listing(db, user, listing_id)


@router.patch(
    "/{listing_id}",
    response_model=ListingOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="İlanı düzenle",
    description=(
        "Yalnızca açan kişi; yalnızca gönderilen alanlar değişir. Başlamış (`LISTING_STARTED`), "
        "iptal edilmiş (`LISTING_CANCELLED`) ya da kaldırılmış (`ITEM_REMOVED`) ilan "
        "düzenlenemez."
    ),
)
def update_listing(
    listing_id: int,
    payload: ListingUpdate,
    background_tasks: BackgroundTasks,
    user: CurrentUser = Depends(_students),
    db: Session = Depends(get_db),
) -> ListingOut:
    listing, rechecked = service.update_listing(db, user, listing_id, payload)
    if rechecked:
        _check_later(db, background_tasks, listing.id)
    return listing


@router.post(
    "/{listing_id}/cancel",
    response_model=ListingOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="İlanı iptal et",
    description="Yalnızca açan kişi. Katılımcılar kalır; tekrar iptal bir şey değiştirmez.",
)
def cancel_listing(
    listing_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> ListingOut:
    return service.cancel_listing(db, user, listing_id)


@router.post(
    "/{listing_id}/join",
    response_model=ListingOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="İlana katıl",
    description=(
        "Doluysa 409 `LISTING_FULL`. Zaten katılımcıysa bir şey değişmez. Açan kişi kendi "
        "ilanına katılamaz (`CANNOT_JOIN_OWN_LISTING`)."
    ),
)
def join_listing(
    listing_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> ListingOut:
    return service.join(db, user, listing_id)


@router.post(
    "/{listing_id}/leave",
    response_model=ListingOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="İlandan ayrıl",
    description=(
        "Katılımcı değilse bir şey değişmez. İptal edilmiş ya da kaldırılmış ilandan da "
        "ayrılınabilir; başlamış ilandan ayrılınamaz (`LISTING_STARTED`)."
    ),
)
def leave_listing(
    listing_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> ListingOut:
    return service.leave(db, user, listing_id)
