"""T-02 katalog uçları (FR-06, UC-03). Yönetici CSV yükleme ucu #34'te (admin modülü)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import service
from .schemas import CourseDetailOut, CourseSummaryOut, TermOut

router = APIRouter(prefix="/courses", tags=["courses"])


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
    course_id: int, _user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> CourseDetailOut:
    return service.get_course_detail(db, course_id)
