"""T-04 uçları: dilekçe (FR-13), imza ve geri çekme (FR-14), AI taslağı (FR-15), PDF (FR-16)."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user, require_roles
from app.modules.users.public import Role

from . import drafts, service
from .schemas import (
    PetitionCreate,
    PetitionDraftIn,
    PetitionDraftOut,
    PetitionOut,
    PetitionPdfLinkOut,
    PetitionTypeValue,
)

router = APIRouter(prefix="/petitions", tags=["petitions"])

_students = require_roles(Role.STUDENT)


@router.get(
    "",
    response_model=Page[PetitionOut],
    responses=error_responses(400, 401, 422),
    summary="Dilekçeler (en yeni üstte)",
    description="`course_id` ile dersin topluluk görünümü (FR-13); `type` ile türe göre. `q` "
    "yalnızca açılmayan ders dilekçelerinde arar; katalog dilekçeleri `course_id` ile bulunur.",
)
def list_petitions(
    course_id: int | None = Query(default=None, description="Ders"),
    petition_type: PetitionTypeValue | None = Query(default=None, alias="type"),
    q: str | None = Query(
        default=None,
        max_length=100,
        description="Açılmayan dersin kodunda (boşluksuz da olur) veya adında arama.",
    ),
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[PetitionOut]:
    page = service.list_petitions(
        db, user.id, params, course_id=course_id, petition_type=petition_type, q=q
    )
    return Page[PetitionOut](items=page.items, next_cursor=page.next_cursor)


@router.post(
    "",
    response_model=PetitionOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Dilekçe aç",
    description="Katalog dersi için kontenjan artırma ya da yeni şube, veya açılmayan ders "
    "(FR-13). Aynı kodla ikinci açılmayan ders dilekçesi 409 `PETITION_DUPLICATE_COURSE`; "
    "güncel dönemde açılan dersin koduyla 422 `COURSE_IN_CATALOG`.",
)
def create_petition(
    payload: PetitionCreate, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> PetitionOut:
    return service.create_petition(db, user.id, payload)


@router.post(
    "/draft",
    response_model=PetitionDraftOut,
    responses=error_responses(401, 403, 404, 409, 422, 429, 503),
    summary="AI destekli dilekçe taslağı",
    description="Tür, ders ve gerekçeden düzenlenebilir bir taslak üretir. Taslak saklanmaz; "
    "yayımlamak için düzenlenmiş metin `POST /petitions` ile gönderilir (FR-15, UC-05 A1). Aynı "
    "kodla açılmayan ders dilekçesi varsa 409 `PETITION_DUPLICATE_COURSE`, ders "
    "güncel dönemde açılıyorsa 422 `COURSE_IN_CATALOG`. Günlük "
    "kullanıcı hakkı dolduysa 429 `AI_USER_LIMIT_REACHED` (`Retry-After`). Yapay zekâ "
    "kullanılamıyorsa 503 `LLM_UNAVAILABLE`; dilekçe elle yazılabilir. Yanıt ~60 sn sürebilir.",
)
def draft_petition(
    payload: PetitionDraftIn, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> PetitionDraftOut:
    return drafts.draft_petition(db, payload, user_id=user.id, roles=user.roles)


@router.get(
    "/{petition_id}",
    response_model=PetitionOut,
    responses=error_responses(401, 404, 422),
    summary="Dilekçe",
)
def get_petition(
    petition_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PetitionOut:
    return service.get_petition(db, user.id, petition_id)


_PDF_RESPONSE = {
    200: {
        "description": "Dilekçenin PDF'i.",
        "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
    }
}


def _pdf_response(pdf: tuple[str, bytes], *, disposition: str) -> Response:
    filename, content = pdf
    return Response(
        content,
        media_type="application/pdf",
        # İmza sayısı değişir: tarayıcı eski PDF'i önbellekten göstermesin.
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/{petition_id}/pdf",
    response_class=Response,
    responses={**_PDF_RESPONSE, **error_responses(401, 403, 404, 422)},
    summary="Dilekçenin PDF'i",
    description="İmzalayanın kendi nüshası: ders, imza tarihi, adı ve e-postası dolu resmî dilekçe "
    "şablonu ve güncel imza sayısı; diğer imzalayanların bilgisi yok (FR-16, UC-05 A3). Yalnızca "
    "dilekçeyi imzalayan indirir; diğerleri 403 `PETITION_NOT_SIGNED`.",
)
def export_pdf(
    petition_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    return _pdf_response(service.export_pdf(db, user.id, petition_id), disposition="attachment")


@router.post(
    "/{petition_id}/pdf-link",
    response_model=PetitionPdfLinkOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 422),
    summary="PDF'i tarayıcıda açan bağlantı",
    description="İmzalayanın nüshasını 5 dakika boyunca giriş başlığı olmadan açar (FR-16). "
    "İmzalamayan 403 `PETITION_NOT_SIGNED`.",
)
def create_pdf_link(
    petition_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PetitionPdfLinkOut:
    return service.create_pdf_link(db, user.id, petition_id)


@router.get(
    "/pdf/{token}",
    response_class=Response,
    responses={**_PDF_RESPONSE, **error_responses(401, 403, 404)},
    summary="Bağlantıdaki PDF",
    description="Giriş istemez; yetki `pdf-link` ucunun verdiği kısa ömürlü anahtardadır. PDF "
    "tarayıcıda açılır (`inline`). Süresi dolan ya da bozuk bağlantı 401 `PDF_LINK_INVALID`.",
)
def open_pdf_link(token: str, db: Session = Depends(get_db)) -> Response:
    return _pdf_response(service.open_pdf_link(db, token), disposition="inline")


@router.put(
    "/{petition_id}/signature",
    response_model=PetitionOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Dilekçeyi imzala",
    description="Bir kez (FR-14); tekrar 409 `PETITION_ALREADY_SIGNED`. Açılmayan ders "
    "dilekçesi eşiğe ulaşınca topluluk açılır, imzalayanlar üye olur (FR-17).",
)
def sign(
    petition_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> PetitionOut:
    return service.sign(db, user.id, petition_id)


@router.delete(
    "/{petition_id}/signature",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 422),
    summary="İmzayı geri çek",
    description="İmza yoksa bir şey değişmez (204). Açılmış topluluk kalır.",
)
def withdraw(
    petition_id: int, user: CurrentUser = Depends(_students), db: Session = Depends(get_db)
) -> Response:
    service.withdraw(db, user.id, petition_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
