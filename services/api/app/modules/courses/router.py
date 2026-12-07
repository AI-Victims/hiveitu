"""T-02 uçları: katalog (FR-06) ve "almak istiyorum" listesi (FR-07, FR-08; #91).

Yönetici CSV yükleme ucu #34'te (admin modülü).
"""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user, require_roles
from app.modules.users.public import Role

from . import service
from .schemas import CourseDetailOut, CourseSummaryOut, DemandIn, MyDemandOut, TermOut

router = APIRouter(prefix="/courses", tags=["courses"])

# Listeye yazma ve kendi listem yalnızca öğrenci rolüyle (rolü olmayan 403).
require_student = require_roles(Role.STUDENT)


@router.get(
    "",
    response_model=Page[CourseSummaryOut],
    responses=error_responses(400, 401, 404, 422),
    summary="Güncel dönemin ders kataloğu",
)
def list_courses(
    q: str | None = Query(
        default=None, max_length=100, description="Ders kodu (boşluksuz da olur) veya adında arama."
    ),
    params: CursorParams = Depends(),
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[CourseSummaryOut]:
    page = service.list_courses(db, params, q)
    return Page[CourseSummaryOut](items=page.items, next_cursor=page.next_cursor)


# `/{course_id}`'den ÖNCE tanımlanmalı.
@router.get(
    "/demands/me",
    response_model=Page[MyDemandOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="'Almak istiyorum' listem (güncel dönem)",
)
def list_my_demands(
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
) -> Page[MyDemandOut]:
    page = service.list_my_demands(db, user.id, params)
    return Page[MyDemandOut](items=page.items, next_cursor=page.next_cursor)


# `/{course_id}`'den ÖNCE tanımlanmalı.
@router.get(
    "/terms/current",
    response_model=TermOut,
    responses=error_responses(401, 404),
    summary="Güncel dönem",
)
def get_current_term(
    _user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> TermOut:
    return service.get_current_term(db)


@router.get(
    "/{course_id}",
    response_model=CourseDetailOut,
    responses=error_responses(401, 404, 422),
    summary="Ders detayı ve şubeleri",
)
def get_course(
    course_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> CourseDetailOut:
    return service.get_course_detail(db, course_id, user.id)


@router.put(
    "/{course_id}/demand",
    response_model=MyDemandOut,
    responses=error_responses(401, 403, 404, 422),
    summary="Dersi listeme ekle veya eğitmen seçimimi değiştir",
)
def set_demand(
    course_id: int,
    body: DemandIn,
    user: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
) -> MyDemandOut:
    return service.set_demand(db, user.id, course_id, body.crn)


@router.delete(
    "/{course_id}/demand",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401, 403, 422),
    summary="Dersi listemden çıkar",
)
def remove_demand(
    course_id: int, user: CurrentUser = Depends(require_student), db: Session = Depends(get_db)
) -> Response:
    service.remove_demand(db, user.id, course_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
