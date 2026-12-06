"""T-02 iş mantığı: CSV yükleme (FR-44), güncel dönem ve katalog (FR-06)."""

from dataclasses import dataclass

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate

from .csv_import import CsvRow, parse_course_csv
from .models import TERM_CODE_MAX, TERM_NAME_MAX, Course, Section, Term
from .schemas import CourseDetailOut, CourseImportReport, CourseSummaryOut, SectionOut, TermOut

COURSE_LIST_NOT_AVAILABLE = "COURSE_LIST_NOT_AVAILABLE"
_LIKE_ESCAPE = "!"

# Türkçe alfabe (q, w, x yabancı adlar için araya eklendi). Harf dışı karakterler (boşluk,
# rakam, noktalama) harflerden önce gelir; listede olmayan harfler en sona.
_TR_ALPHABET = {ch: i for i, ch in enumerate("abcçdefgğhıijklmnoöpqrsştuüvwxyz")}


def turkish_sort_key(text: str) -> tuple[tuple[int, int], ...]:
    lowered = text.replace("I", "ı").replace("İ", "i").lower()
    return tuple(
        (1, _TR_ALPHABET[ch])
        if ch in _TR_ALPHABET
        else ((2, ord(ch)) if ch.isalpha() else (0, ord(ch)))
        for ch in lowered
    )


@dataclass(frozen=True)
class CourseRef:
    """Diğer modüllere açılan ders bilgisi (#15, #16, #91). ORM nesnesi dışarı verilmez."""

    id: int
    term_id: int
    term_code: str
    code: str
    name: str
    is_active: bool


# ---------------------------------------------------------------------------
# CSV yükleme (ADR-0011 §3)
# ---------------------------------------------------------------------------
def _validated_term(code: str, name: str) -> tuple[str, str]:
    code, name = code.strip(), " ".join(name.split())
    if not code or not name or len(code) > TERM_CODE_MAX or len(name) > TERM_NAME_MAX:
        raise AppError(
            "TERM_INVALID",
            f"Dönem kodu (en fazla {TERM_CODE_MAX} karakter) ve dönem adı (en fazla "
            f"{TERM_NAME_MAX} karakter) boş olamaz.",
            status_code=422,
        )
    return code, name


def _upsert_term(db: Session, code: str, name: str) -> Term:
    term = db.scalars(select(Term).where(Term.code == code)).first()
    if term is None:
        term = Term(code=code, name=name)
        db.add(term)
        db.flush()
    else:
        term.name = name
    return term


def _upsert_course(db: Session, term: Term, row: CsvRow, existing: dict[str, Course]) -> Course:
    course = existing.get(row.course_code)
    if course is None:
        course = Course(term_id=term.id, code=row.course_code, name=row.course_name)
        db.add(course)
        db.flush()
        existing[row.course_code] = course
    else:
        course.name = row.course_name
        course.is_active = True
    return course


def _upsert_section(
    db: Session, term: Term, course: Course, row: CsvRow, existing: dict[str, Section]
) -> None:
    section = existing.get(row.crn)
    if section is None:
        db.add(
            Section(term_id=term.id, course_id=course.id, crn=row.crn, instructor=row.instructor)
        )
        return
    section.course_id = course.id
    section.instructor = row.instructor
    section.is_active = True


def import_course_csv(
    db: Session, *, term_code: str, term_name: str, data: bytes
) -> CourseImportReport:
    """Dönemin ders listesini CSV'den yükler (FR-44).

    Dosya seviyesi hatada `CsvInvalidError` (422) fırlatır ve hiçbir şey yazmaz. Geçerli
    satırlar tek transaction'da upsert edilir; dosyada olmayan ders ve şubeler pasifleşir.
    Dönem kodu veya adı geçersizse `422 TERM_INVALID`; aynı dönem aynı anda başka bir
    yüklemeyle eklendiyse (ör. çift tıklama) `409 CATALOG_IMPORT_CONFLICT`.
    """
    term_code, term_name = _validated_term(term_code, term_name)
    parsed = parse_course_csv(data)
    report = CourseImportReport(
        term_code=term_code,
        courses_loaded=len({row.course_code for row in parsed.rows}),
        sections_loaded=len(parsed.rows),
        courses_deactivated=0,
        sections_deactivated=0,
        skipped_rows=parsed.skipped,
    )
    if not parsed.rows:
        # Hiç geçerli satır yoksa mevcut katalog olduğu gibi kalır (tümü pasifleşmesin).
        return report

    try:
        term = _upsert_term(db, term_code, term_name)
        courses = {c.code: c for c in db.scalars(select(Course).where(Course.term_id == term.id))}
        sections = {s.crn: s for s in db.scalars(select(Section).where(Section.term_id == term.id))}
        upserted: set[str] = set()
        for row in parsed.rows:
            if row.course_code in upserted:
                course = courses[row.course_code]  # dersin adı ilk satırından alınır
            else:
                course = _upsert_course(db, term, row, courses)
                upserted.add(row.course_code)
            _upsert_section(db, term, course, row, sections)

        loaded_codes = {row.course_code for row in parsed.rows}
        loaded_crns = {row.crn for row in parsed.rows}
        for course in courses.values():
            if course.is_active and course.code not in loaded_codes:
                course.is_active = False
                report.courses_deactivated += 1
        for section in sections.values():
            if section.is_active and section.crn not in loaded_crns:
                section.is_active = False
                report.sections_deactivated += 1
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "CATALOG_IMPORT_CONFLICT",
            "Bu dönem için aynı anda başka bir yükleme yapıldı. Lütfen tekrar deneyin.",
        ) from exc
    except Exception:
        db.rollback()
        raise
    return report


# ---------------------------------------------------------------------------
# Güncel dönem
# ---------------------------------------------------------------------------
def set_current_term(db: Session, term_code: str) -> None:
    """Dönemi güncel yapar; diğer dönemler güncel olmaktan çıkar (ADR-0011 §3.3)."""
    term = db.scalars(select(Term).where(Term.code == term_code).with_for_update()).first()
    if term is None:
        raise NotFoundError("TERM_NOT_FOUND", "Dönem bulunamadı.")
    db.execute(update(Term).where(Term.id != term.id).values(is_current=False))
    term.is_current = True
    db.commit()


def _current_term(db: Session) -> Term:
    """Güncel dönem; yoksa ya da aktif dersi yoksa UC-03 E1 hatası."""
    term = db.scalars(select(Term).where(Term.is_current.is_(True))).first()
    has_courses = term is not None and db.scalar(
        select(exists().where(Course.term_id == term.id, Course.is_active.is_(True)))
    )
    if term is None or not has_courses:
        raise NotFoundError(COURSE_LIST_NOT_AVAILABLE, "Bu dönemin ders listesi henüz yüklenmedi.")
    return term


def get_current_term(db: Session) -> TermOut:
    term = _current_term(db)
    return TermOut(code=term.code, name=term.name)


# ---------------------------------------------------------------------------
# Katalog (FR-06)
# ---------------------------------------------------------------------------
def _like_pattern(text: str) -> str:
    escaped = (
        text.replace(_LIKE_ESCAPE, _LIKE_ESCAPE * 2)
        .replace("%", f"{_LIKE_ESCAPE}%")
        .replace("_", f"{_LIKE_ESCAPE}_")
    )
    return f"%{escaped}%"


def _summary(course: Course) -> CourseSummaryOut:
    instructors = sorted(
        {s.instructor for s in course.sections if s.is_active}, key=turkish_sort_key
    )
    return CourseSummaryOut(
        id=course.id, code=course.code, name=course.name, instructors=instructors
    )


def list_courses(
    db: Session, params: CursorParams, q: str | None = None
) -> CursorPage[CourseSummaryOut]:
    """Güncel dönemin aktif dersleri, kod sırasıyla. `q` kodda (boşluksuz) ve adda arar."""
    term = _current_term(db)
    stmt = select(Course).where(Course.term_id == term.id, Course.is_active.is_(True))
    query = " ".join((q or "").split())
    if query:
        code_query = query.replace(" ", "")
        stmt = stmt.where(
            or_(
                func.replace(Course.code, " ", "").ilike(
                    _like_pattern(code_query), escape=_LIKE_ESCAPE
                ),
                Course.name.ilike(_like_pattern(query), escape=_LIKE_ESCAPE),
            )
        )
    page = paginate(db, stmt, params, order_by=(Course.code, Course.id), descending=False)
    return CursorPage(items=[_summary(c) for c in page.items], next_cursor=page.next_cursor)


def _active_course(db: Session, course_id: int) -> Course | None:
    course = db.get(Course, course_id)
    return course if course is not None and course.is_active else None


def get_course_detail(db: Session, course_id: int) -> CourseDetailOut:
    course = _active_course(db, course_id)
    if course is None:
        raise NotFoundError("COURSE_NOT_FOUND", "Ders bulunamadı.")
    return CourseDetailOut(
        id=course.id,
        code=course.code,
        name=course.name,
        term=TermOut(code=course.term.code, name=course.term.name),
        sections=[
            SectionOut(crn=s.crn, instructor=s.instructor) for s in course.sections if s.is_active
        ],
    )


def get_course(db: Session, course_id: int) -> CourseRef | None:
    """Ders (pasif olsa da) ya da `None`. Diğer modüller `is_active`'e kendileri bakar."""
    course = db.get(Course, course_id)
    if course is None:
        return None
    return CourseRef(
        id=course.id,
        term_id=course.term_id,
        term_code=course.term.code,
        code=course.code,
        name=course.name,
        is_active=course.is_active,
    )
