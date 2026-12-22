"""T-12.1 uçları: içerik bildirme (FR-40) ve moderasyon kuyruğu (FR-42); ADR-0013 §5–§6."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user, require_roles
from app.modules.users.public import Role

from . import service
from .models import ItemState, ItemType
from .schemas import (
    INT_MAX,
    QueueItemOut,
    QueueSort,
    QueueSource,
    ReportIn,
    ReportOut,
    UncheckedItemOut,
)

# Prefix yok: bildirme `/reports`, kuyruk `/moderation/...` altındadır.
router = APIRouter(tags=["moderation"])

# Hangi toplulukların moderatörü olduğuna servis bakar.
_moderators = require_roles(Role.COMMUNITY_MODERATOR, Role.ADMIN)


@router.post(
    "/reports",
    response_model=ReportOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="İçerik bildir",
    description=(
        "Başlık, yorum ya da asistan cevabını gerekçesiyle topluluğun moderatörlerine bildirir. "
        "İçerik görünür kalır. 409 kodları: `ALREADY_REPORTED` (aynı öğe bir kez bildirilir), "
        "`CANNOT_REPORT_OWN_ITEM`, `ITEM_REMOVED`, `ANSWER_VERSION_OUTDATED` (cevap yenilendi)."
    ),
)
def create_report(
    payload: ReportIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportOut:
    return ReportOut.model_validate(service.report_item(db, user, payload))


@router.get(
    "/moderation/queue",
    response_model=Page[QueueItemOut],
    responses=error_responses(400, 401, 403, 422),
    summary="Moderasyon kuyruğu",
    description=(
        "Moderatör yalnızca atandığı toplulukların öğelerini, admin hepsini görür. Önce açık "
        "öğeler, sonra seçilen sıralama; eşitlikte son bildirim zamanı (yeni üstte). Filtreler "
        "birlikte uygulanır. Cursor yalnızca üretildiği `sort` ile geçerlidir (400 "
        "`INVALID_CURSOR`)."
    ),
)
def list_queue(
    state: ItemState | None = Query(default=None, description="Verilmezse her durum."),
    community_id: int | None = Query(default=None),
    sort: QueueSort = Query(
        default=QueueSort.NEWEST,
        description="`newest`: son bildirim; `reports`: yeni bildirim sayısı; `ai_score`: AI "
        "işaretlerinin en yüksek puanı.",
    ),
    item_type: ItemType | None = Query(default=None),
    source: QueueSource | None = Query(
        default=None,
        description="`reported`: en az bir kez bildirilmiş; `ai`: AI'ın işaretlediği. İkisi "
        "birden olan öğe ikisinde de çıkar.",
    ),
    min_reports: int | None = Query(
        default=None,
        ge=1,
        le=INT_MAX,
        description="Son reddetmeden sonraki en az bildirim sayısı (`new_report_count`).",
    ),
    min_ai_score: float | None = Query(
        default=None,
        ge=0,
        le=1,
        description="AI işaretlerinin en yüksek puanı en az bu kadar; işareti olmayan öğe 0.",
    ),
    reopened: bool = Query(
        default=False,
        description="`true`: yalnızca reddedildikten sonra yeniden bildirilmiş açık öğeler.",
    ),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(_moderators),
    db: Session = Depends(get_db),
) -> Page[QueueItemOut]:
    page = service.list_queue(
        db,
        user,
        params,
        state=state,
        community_id=community_id,
        sort=sort,
        item_type=item_type,
        source=source,
        min_reports=min_reports,
        min_ai_score=min_ai_score,
        reopened=reopened,
    )
    return Page[QueueItemOut](items=page.items, next_cursor=page.next_cursor)


@router.get(
    "/moderation/unchecked",
    response_model=Page[UncheckedItemOut],
    responses=error_responses(400, 401, 403, 422),
    summary="Kontrol edilemeyen içerik",
    description=(
        "AI'ın kontrol edemediği (kesinti, dolu bütçe, geçersiz yanıt) ve kuyrukta olmayan içerik; "
        "en eski önce. Moderatör yalnızca atandığı toplulukların öğelerini, admin hepsini görür."
    ),
)
def list_unchecked(
    community_id: int | None = Query(default=None),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(_moderators),
    db: Session = Depends(get_db),
) -> Page[UncheckedItemOut]:
    page = service.list_unchecked(db, user, params, community_id=community_id)
    return Page[UncheckedItemOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "/moderation/unchecked/{check_id}/queue",
    response_model=QueueItemOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Kontrol edilemeyen içeriği kuyruğa al",
    description=(
        "Öğe açık ve bildirimsiz olarak kuyruğa girer; kaldırma ve reddetme kuyruk uçlarıyla "
        "yapılır. Tekrarlanabilir: kuyrukta satırı varsa (reddedilmiş ya da kaldırılmış olsa da) "
        "değişmeden döner. 409 kodları: `CHECK_NOT_UNCHECKED` (kontrol bu arada bitti), "
        "`ITEM_REMOVED` (içerik kaldırılmış ya da silinmiş)."
    ),
)
def queue_unchecked_item(
    check_id: int,
    user: CurrentUser = Depends(_moderators),
    db: Session = Depends(get_db),
) -> QueueItemOut:
    return service.queue_unchecked(db, user, check_id)


@router.post(
    "/moderation/items/{moderation_item_id}/remove",
    response_model=QueueItemOut,
    responses=error_responses(401, 403, 404, 422),
    summary="İçeriği kaldır",
    description=(
        "İçerik herkese kaldırılmış görünür ve yazarına bildirim gider. Tekrarlanabilir: zaten "
        "kaldırılmış öğede bir şey değişmez. Moderatör kendi içeriği hakkında karar veremez "
        "(403 `CANNOT_MODERATE_OWN_ITEM`); admin verebilir."
    ),
)
def remove_item(
    moderation_item_id: int,
    user: CurrentUser = Depends(_moderators),
    db: Session = Depends(get_db),
) -> QueueItemOut:
    return service.remove_item(db, user, moderation_item_id)


@router.post(
    "/moderation/items/{moderation_item_id}/dismiss",
    response_model=QueueItemOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Bildirimi reddet",
    description=(
        "İçerik görünür kalır; yeni bir bildirim öğeyi yeniden açar. Kaldırılmış öğe "
        "reddedilemez (409 `ITEM_REMOVED`). Moderatör kendi içeriği hakkında karar veremez "
        "(403 `CANNOT_MODERATE_OWN_ITEM`); admin verebilir."
    ),
)
def dismiss_item(
    moderation_item_id: int,
    user: CurrentUser = Depends(_moderators),
    db: Session = Depends(get_db),
) -> QueueItemOut:
    return service.dismiss_item(db, user, moderation_item_id)
