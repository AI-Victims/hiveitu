"""Yönetim uçları: T-12.1 (#34; FR-43, FR-44, FR-46), T-12.3 (#218; FR-45, FR-47).

Hepsi yalnızca `admin` rolüne açıktır.
"""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, require_roles
from app.modules.courses.public import (
    MAX_CSV_BYTES,
    REQUIRED_COLUMNS,
    CourseImportReport,
    CsvInvalidError,
)
from app.modules.events.public import ClubRef
from app.modules.locations.public import LocationOut
from app.modules.users.public import Role

from . import service
from .schemas import (
    AdminUserOut,
    ClubCreate,
    CurrentTermIn,
    CurrentTermOut,
    DemoAccountIn,
    LocationCreate,
    LocationUpdate,
    PetitionThresholdIn,
    PetitionThresholdOut,
    PetitionThresholdUpdateOut,
    UserRolesIn,
    UserStatusIn,
)

require_admin = require_roles(Role.ADMIN)

# Multipart zarfı ve form alanları için pay; dosyanın kendisini courses tam sınırla kontrol eder.
MAX_IMPORT_BODY_BYTES = MAX_CSV_BYTES + 64 * 1024
_IMPORT_PATH = "/courses/import"


class _AdminRoute(APIRoute):
    """CSV yüklemede Content-Length sınırı aşan isteği gövde okunmadan reddeder (kalıp: slides).

    FastAPI form gövdesini giriş kontrolünden önce okur; sınır olmasa kimliksiz bir istek
    sunucuya istediği kadar veri yazdırabilirdi.
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()
        if not self.path.endswith(_IMPORT_PATH):
            return handler

        async def limited(request: Request) -> Response:
            length = request.headers.get("content-length", "")
            if length.isdigit() and int(length) > MAX_IMPORT_BODY_BYTES:
                raise CsvInvalidError(
                    message="Dosya en fazla 2 MB olabilir.",
                    details={"expected_columns": list(REQUIRED_COLUMNS)},
                )
            return await handler(request)

        return limited


router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
    route_class=_AdminRoute,
)


# ---------------------------------------------------------------------------
# Kullanıcılar (FR-43)
# ---------------------------------------------------------------------------
@router.get(
    "/users",
    response_model=Page[AdminUserOut],
    responses=error_responses(400, 401, 403, 422),
    summary="Kullanıcı listesi",
)
def list_users(
    q: str | None = Query(default=None, max_length=100, description="E-posta veya adda arama."),
    params: CursorParams = Depends(),
    db: Session = Depends(get_db),
) -> Page[AdminUserOut]:
    page = service.list_users(db, params, q)
    return Page[AdminUserOut](items=page.items, next_cursor=page.next_cursor)


@router.get(
    "/users/{user_id}",
    response_model=AdminUserOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Kullanıcı",
)
def get_user(user_id: int, db: Session = Depends(get_db)) -> AdminUserOut:
    return service.get_user(db, user_id)


@router.put(
    "/users/{user_id}/roles",
    response_model=AdminUserOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Kullanıcının rollerini değiştir",
    description=(
        "Roller verilen kümeyle değişir ve kullanıcının bir sonraki isteğinde geçerli olur. "
        "Yönetici kendi `admin` rolünü kaldıramaz (`409 ADMIN_SELF_DEMOTION`); e-postası "
        "doğrulanmamış hesaba rol verilmez (`409 USER_NOT_VERIFIED`). `club_representative` "
        "kulüp temsilcilerinden gelir: kulübü olmayana verilemez, kulübü olandan alınamaz "
        "(`409 CLUB_ROLE_MANAGED`)."
    ),
)
def set_user_roles(
    user_id: int,
    body: UserRolesIn,
    admin: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    return service.set_user_roles(db, admin.id, user_id, body.roles)


@router.put(
    "/users/{user_id}/status",
    response_model=AdminUserOut,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Hesabı askıya al veya etkinleştir",
    description=(
        "Askıya almak açık oturumları hemen ve kalıcı olarak kapatır; etkinleştirilen kullanıcı "
        "yeniden giriş yapar. Yönetici kendini askıya alamaz (`409 ADMIN_SELF_SUSPENSION`)."
    ),
)
def set_user_status(
    user_id: int,
    body: UserStatusIn,
    admin: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    return service.set_user_status(db, admin.id, user_id, body.status)


@router.put(
    "/users/{user_id}/demo",
    response_model=AdminUserOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Demo hesabı olarak işaretle veya işareti kaldır",
    description=(
        "Demo hesabı `POST /checkins`'i konumsuz çağırabilir: mesafe kontrolü atlanır, check-in ve "
        "kazanılan rozetler `is_demo` ile kaydedilir (FR-35, ADR-0010 §4). Aynı değeri yeniden "
        "göndermek hata değildir."
    ),
)
def set_demo_account(
    user_id: int,
    body: DemoAccountIn,
    admin: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    return service.set_demo_account(db, admin.id, user_id, body.is_demo)


# ---------------------------------------------------------------------------
# Dersler (FR-44)
# ---------------------------------------------------------------------------
@router.post(
    _IMPORT_PATH,
    response_model=CourseImportReport,
    responses=error_responses(401, 403, 409, 422),
    summary="Dönemin ders listesini CSV'den yükle",
    description=(
        f"UTF-8 CSV, en fazla 2 MB; sütunlar: {', '.join(REQUIRED_COLUMNS)}. "
        "Geçersiz satırlar atlanır ve gerekçesiyle raporda listelenir. Sütunları yanlış dosya "
        "bütünüyle reddedilir: `422 CSV_INVALID`, `details.expected_columns`. `make_current`, "
        "en az bir ders yüklendiyse dönemi güncel yapar."
    ),
)
def import_courses(
    file: Annotated[UploadFile, File(description="CSV (UTF-8), en fazla 2 MB.")],
    term_code: Annotated[str, Form(examples=["2026-2027-bahar"])],
    term_name: Annotated[str, Form(examples=["2026–2027 Bahar"])],
    make_current: Annotated[bool, Form(description="Yüklenen dönemi güncel yap.")] = False,
    db: Session = Depends(get_db),
) -> CourseImportReport:
    return service.import_courses(
        db,
        term_code=term_code,
        term_name=term_name,
        # Sınırın bir bayt fazlası yeter: courses büyük dosyayı bundan anlar.
        data=file.file.read(MAX_CSV_BYTES + 1),
        make_current=make_current,
    )


@router.put(
    "/terms/current",
    response_model=CurrentTermOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Güncel dönemi değiştir",
)
def set_current_term(body: CurrentTermIn, db: Session = Depends(get_db)) -> CurrentTermOut:
    service.set_current_term(db, body.term_code)
    return CurrentTermOut(term_code=body.term_code)


# ---------------------------------------------------------------------------
# Dilekçe imza eşiği (FR-46)
# ---------------------------------------------------------------------------
@router.get(
    "/petition-threshold",
    response_model=PetitionThresholdOut,
    responses=error_responses(401, 403),
    summary="Dilekçe imza eşiği",
)
def get_petition_threshold(db: Session = Depends(get_db)) -> PetitionThresholdOut:
    return service.get_petition_threshold(db)


@router.put(
    "/petition-threshold",
    response_model=PetitionThresholdUpdateOut,
    responses=error_responses(401, 403, 422),
    summary="Dilekçe imza eşiğini belirle",
    description=(
        "Eşik düşerse ya da ilk kez belirlenirse, eşiği zaten geçmiş açılmayan ders "
        "dilekçelerinin toplulukları hemen açılır. Yükselen eşik açılmış toplulukları kapatmaz. "
        "Yöneticinin değeri silinip sunucu ayarına dönülemez; gerekirse #34'ün sonraki "
        "PR'larında DELETE ucu eklenir."
    ),
)
def set_petition_threshold(
    body: PetitionThresholdIn, db: Session = Depends(get_db)
) -> PetitionThresholdUpdateOut:
    return service.set_petition_threshold(db, body.threshold)


# ---------------------------------------------------------------------------
# Kampüs noktaları (FR-45, #218)
# ---------------------------------------------------------------------------
@router.post(
    "/locations",
    response_model=LocationOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 409, 422),
    summary="Kampüs noktası ekle",
    description=(
        "Nokta hemen etkinliklerde ve check-in'de kullanılabilir. Kısa ad (`code`) kalıcıdır; "
        "kaldırılmış bir noktanınki de yeniden kullanılamaz (`409 LOCATION_CODE_TAKEN`)."
    ),
)
def create_location(body: LocationCreate, db: Session = Depends(get_db)) -> LocationOut:
    return service.create_location(db, body)


@router.patch(
    "/locations/{location_id}",
    response_model=LocationOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Kampüs noktasını düzenle",
    description="Yalnızca gönderilen alanlar değişir. `code` değiştirilemez (422).",
)
def update_location(
    location_id: int, body: LocationUpdate, db: Session = Depends(get_db)
) -> LocationOut:
    return service.update_location(db, location_id, body)


@router.delete(
    "/locations/{location_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Kampüs noktasını kaldır",
    description=(
        "Süren veya yaklaşan (iptal edilmemiş) etkinliği olan nokta kaldırılmaz "
        "(`409 LOCATION_HAS_UPCOMING_EVENTS`); önce etkinlikler taşınmalı ya da iptal edilmeli. "
        "Kaldırılan nokta listelerden çıkar; geçmiş etkinlikler ve check-in'ler kalır."
    ),
)
def remove_location(location_id: int, db: Session = Depends(get_db)) -> Response:
    service.remove_location(db, location_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Kulüpler ve temsilciler (FR-47, #218)
# ---------------------------------------------------------------------------
@router.post(
    "/clubs",
    response_model=ClubRef,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 409, 422),
    summary="Kulüp oluştur",
    description="Ad baştaki/sondaki ve tekrarlanan boşluklar atılarak kaydedilir.",
)
def create_club(body: ClubCreate, db: Session = Depends(get_db)) -> ClubRef:
    return service.create_club(db, body.name)


@router.get(
    "/clubs/{club_id}/representatives",
    response_model=Page[AdminUserOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Kulübün temsilcileri",
)
def list_club_representatives(
    club_id: int, params: CursorParams = Depends(), db: Session = Depends(get_db)
) -> Page[AdminUserOut]:
    page = service.list_club_representatives(db, club_id, params)
    return Page[AdminUserOut](items=page.items, next_cursor=page.next_cursor)


@router.put(
    "/clubs/{club_id}/representatives/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Kulübe temsilci ata",
    description=(
        "Kullanıcı kulüp adına etkinlik yayımlayabilir ve `club_representative` rolünü alır; "
        "ikisi de bir sonraki istekte geçerli. Zaten temsilciyse bir şey değişmez. E-postası "
        "doğrulanmamış hesap atanamaz (`409 USER_NOT_VERIFIED`)."
    ),
)
def add_club_representative(
    club_id: int,
    user_id: int,
    admin: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    service.add_club_representative(db, admin.id, club_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/clubs/{club_id}/representatives/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 404, 422),
    summary="Kulüp temsilciliğini geri al",
    description=(
        "Kulüp adına etkinlik açma yetkisi hemen kalkar. Kullanıcının temsilcisi olduğu başka "
        "kulüp kalmadıysa `club_representative` rolü de kalkar. Temsilci değilse bir şey "
        "değişmez."
    ),
)
def remove_club_representative(
    club_id: int,
    user_id: int,
    admin: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    service.remove_club_representative(db, admin.id, club_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
