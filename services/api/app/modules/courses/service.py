"""T-02 iş mantığı: CSV yükleme (FR-44), güncel dönem ve katalog (FR-06)."""

from dataclasses import dataclass

from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate

from .csv_import import CsvRow, normalize_course_code, parse_course_csv
from .models import TERM_CODE_MAX, TERM_NAME_MAX, Course, CourseDemand, Section, Term
from .schemas import (
    CourseDetailOut,
    CourseImportReport,
    CourseSummaryOut,
    DemandChoiceOut,
    InstructorPreferenceOut,
    MyDemandOut,
    SectionOut,
    TermOut,
)

_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali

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
        # Yalnızca yinelenen anahtar eşzamanlı yüklemedir; diğer bütünlük hataları bir hatadır
        # ve 500 olarak görünmeli (ADR-0014 §2.3, #178).
        if getattr(exc.orig, "args", (None,))[0] != _MYSQL_DUPLICATE_ENTRY:
            raise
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
    """Dönemi güncel yapar; diğer dönemler güncel olmaktan çıkar (ADR-0011 §3.3).

    Dönemlerin hepsi id sırasıyla kilitlenir: aynı anda iki farklı döneme geçiş yapan istekler
    sırayla çalışır ve son gelen kazanır. Yalnızca hedef dönemi kilitleyip ardından diğerlerini
    güncellemek, iki isteğin birbirinin satırını beklemesine ve `1213 Deadlock`'a yol açıyordu
    (#178, ADR-0014). Dönem tablosu yarıyıl başına bir satır olduğu için kilit küçüktür.
    """
    terms = db.scalars(
        select(Term).order_by(Term.id).with_for_update().execution_options(populate_existing=True)
    ).all()
    target = next((term for term in terms if term.code == term_code), None)
    if target is None:
        raise NotFoundError("TERM_NOT_FOUND", "Dönem bulunamadı.")
    for term in terms:
        term.is_current = term.id == target.id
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


def _active_instructors(course: Course) -> list[str]:
    return sorted({s.instructor for s in course.sections if s.is_active}, key=turkish_sort_key)


def _summary(course: Course, demand_count: int) -> CourseSummaryOut:
    return CourseSummaryOut(
        id=course.id,
        code=course.code,
        name=course.name,
        instructors=_active_instructors(course),
        demand_count=demand_count,
    )


def list_courses(
    db: Session, params: CursorParams, q: str | None = None
) -> CursorPage[CourseSummaryOut]:
    """Güncel dönemin aktif dersleri, kod sırasıyla. `q` kodda (boşluksuz) ve adda arar."""
    term = _current_term(db)
    stmt = select(Course).where(Course.term_id == term.id, Course.is_active.is_(True))
    # MySQL harmanlaması `ı`'yı `i` saymaz (#301): aramada ve adda `ı` → `i` çevrilir.
    query = " ".join((q or "").split()).replace("ı", "i")
    if query:
        code_query = query.replace(" ", "")
        stmt = stmt.where(
            or_(
                func.replace(Course.code, " ", "").ilike(
                    _like_pattern(code_query), escape=_LIKE_ESCAPE
                ),
                func.replace(Course.name, "ı", "i").ilike(
                    _like_pattern(query), escape=_LIKE_ESCAPE
                ),
            )
        )
    page = paginate(db, stmt, params, order_by=(Course.code, Course.id), descending=False)
    counts = _demand_counts(db, [c.id for c in page.items])
    return CursorPage(
        items=[_summary(c, counts.get(c.id, 0)) for c in page.items], next_cursor=page.next_cursor
    )


def _active_course(db: Session, course_id: int) -> Course | None:
    course = db.get(Course, course_id)
    return course if course is not None and course.is_active else None


def get_course_detail(db: Session, course_id: int, user_id: int) -> CourseDetailOut:
    course = _active_course(db, course_id)
    if course is None:
        raise NotFoundError("COURSE_NOT_FOUND", "Ders bulunamadı.")
    mine = _find_demand(db, user_id, course.id)
    return CourseDetailOut(
        id=course.id,
        code=course.code,
        name=course.name,
        term=TermOut(code=course.term.code, name=course.term.name),
        sections=[
            SectionOut(crn=s.crn, instructor=s.instructor) for s in course.sections if s.is_active
        ],
        demand_count=_demand_counts(db, [course.id]).get(course.id, 0),
        instructor_preferences=_instructor_preferences(db, course),
        my_demand=None if mine is None else DemandChoiceOut(**_choice(mine)),
    )


def get_course(db: Session, course_id: int) -> CourseRef | None:
    """Ders (pasif olsa da) ya da `None`. Diğer modüller `is_active`'e kendileri bakar."""
    course = db.get(Course, course_id)
    return None if course is None else _ref(course)


def find_active_course_by_code(db: Session, code: str) -> CourseRef | None:
    """Güncel dönemde açılan (aktif) ders ya da `None`; kod CSV'deki kuralla normalize edilir."""
    normalized = normalize_course_code(code)
    if normalized is None:
        return None
    course = db.scalars(
        select(Course)
        .join(Term, Course.term_id == Term.id)
        .where(Term.is_current.is_(True), Course.is_active.is_(True), Course.code == normalized)
    ).first()
    return None if course is None else _ref(course)


def _ref(course: Course) -> CourseRef:
    return CourseRef(
        id=course.id,
        term_id=course.term_id,
        term_code=course.term.code,
        code=course.code,
        name=course.name,
        is_active=course.is_active,
    )


# ---------------------------------------------------------------------------
# "Almak istiyorum" listesi ve talep sayıları (FR-07, FR-08, UC-03 A1; #91)
# ---------------------------------------------------------------------------
def _find_demand(db: Session, user_id: int, course_id: int) -> CourseDemand | None:
    return db.scalars(
        select(CourseDemand).where(
            CourseDemand.user_id == user_id, CourseDemand.course_id == course_id
        )
    ).first()


def _demand_counts(db: Session, course_ids: list[int]) -> dict[int, int]:
    """Derslerin talep sayıları tek sorguda (katalog sayfasında N+1 yok)."""
    if not course_ids:
        return {}
    rows = db.execute(
        select(CourseDemand.course_id, func.count())
        .where(CourseDemand.course_id.in_(course_ids))
        .group_by(CourseDemand.course_id)
    )
    return {course_id: count for course_id, count in rows}


def _instructor_preferences(db: Session, course: Course) -> list[InstructorPreferenceOut]:
    """Aktif şubelerin eğitmenleri ve tercih sayıları; eğitmen adına göre toplanır."""
    rows = db.execute(
        select(Section.instructor, func.count())
        .join(CourseDemand, CourseDemand.section_id == Section.id)
        .where(Section.course_id == course.id, Section.is_active.is_(True))
        .group_by(Section.instructor)
    )
    counts = {instructor: count for instructor, count in rows}
    return [
        InstructorPreferenceOut(instructor=name, count=counts.get(name, 0))
        for name in _active_instructors(course)
    ]


def _choice(demand: CourseDemand) -> dict[str, str | None]:
    section = demand.section
    return {
        "crn": section.crn if section else None,
        "instructor": section.instructor if section else None,
    }


def _my_demand_out(demand: CourseDemand, demand_count: int) -> MyDemandOut:
    course = demand.course
    return MyDemandOut(
        course_id=course.id,
        code=course.code,
        name=course.name,
        is_active=course.is_active,
        demand_count=demand_count,
        **_choice(demand),
    )


def _addable_course(db: Session, course_id: int) -> Course:
    """Listeye eklenebilecek ders: güncel dönemin aktif dersi (FR-07)."""
    course = _active_course(db, course_id)
    if course is None or not course.term.is_current:
        raise NotFoundError("COURSE_NOT_FOUND", "Ders bulunamadı.")
    return course


def _chosen_section(db: Session, course: Course, crn: str | None) -> Section | None:
    if crn is None:
        return None
    section = db.scalars(
        select(Section).where(
            Section.course_id == course.id, Section.crn == crn, Section.is_active.is_(True)
        )
    ).first()
    if section is None:
        raise AppError(
            "SECTION_INVALID",
            f"{crn} CRN'li şube bu dersin aktif şubeleri arasında yok.",
            status_code=422,
        )
    return section


def set_demand(db: Session, user_id: int, course_id: int, crn: str | None) -> MyDemandOut:
    """Dersi listeye ekler ya da eğitmen seçimini değiştirir; tekrarında sonuç aynıdır."""
    course = _addable_course(db, course_id)
    section = _chosen_section(db, course, crn)
    section_id = section.id if section else None

    # Tek atomik ifade: satır yoksa eklenir, varsa (eşzamanlı bir istek eklemiş olsa da) şube
    # güncellenir. Önceki "ekle → unique hatası → SAVEPOINT geri al → var olanı oku → güncelle"
    # yolu eşzamanlı isteklerde 500 veriyordu: düz SELECT, REPEATABLE READ anlık görüntüsünde
    # sonradan commit edilen satırı göremiyordu (`NoResultFound`); kilitli okuma ise unique
    # hatasının bıraktığı paylaşımlı kilidi yükseltmek zorunda kalıyor ve bekleyen istekler
    # birbirini kilitliyordu (`1213 Deadlock`; `FOR UPDATE`'te her zaman, `FOR SHARE`'de şube
    # değişirken). Bkz. #98 incelemesi (M-01), #101 (aynı kilit sorunu).
    upsert = mysql_insert(CourseDemand).values(
        user_id=user_id, course_id=course.id, section_id=section_id
    )
    unchanged = CourseDemand.section_id.is_not_distinct_from(upsert.inserted.section_id)
    db.execute(
        upsert.on_duplicate_key_update(
            # Sıra önemli: MySQL atamaları soldan sağa yapar; `updated_at` eski şubeyle
            # karşılaştırılır ve yalnızca şube değişince güncellenir (ORM'deki `onupdate` gibi).
            [
                (
                    "updated_at",
                    func.if_(unchanged, CourseDemand.updated_at, upsert.inserted.updated_at),
                ),
                ("section_id", upsert.inserted.section_id),
            ]
        )
    )
    # Satırın yazma kilidi upsert'ten beri bu işlemde: kilitli okuma son hâlini görür ve
    # yükseltme gerekmez. `populate_existing`: oturumda eski bir kopya varsa tazelenir.
    demand = db.scalars(
        select(CourseDemand)
        .where(CourseDemand.user_id == user_id, CourseDemand.course_id == course.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    db.commit()
    db.refresh(demand)
    return _my_demand_out(demand, _demand_counts(db, [course.id]).get(course.id, 0))


def remove_demand(db: Session, user_id: int, course_id: int) -> None:
    """Dersi listeden çıkarır; ders pasif olsa ya da listede olmasa da hata vermez."""
    db.execute(
        delete(CourseDemand).where(
            CourseDemand.user_id == user_id, CourseDemand.course_id == course_id
        )
    )
    db.commit()


def list_my_demands(db: Session, user_id: int, params: CursorParams) -> CursorPage[MyDemandOut]:
    """Güncel dönemdeki listem, ders kodu sırasıyla; pasifleşen dersler `is_active=False`."""
    term = _current_term(db)
    stmt = (
        select(Course)
        .join(CourseDemand, CourseDemand.course_id == Course.id)
        .where(CourseDemand.user_id == user_id, Course.term_id == term.id)
    )
    page = paginate(db, stmt, params, order_by=(Course.code, Course.id), descending=False)
    course_ids = [c.id for c in page.items]
    demands = (
        {
            d.course_id: d
            for d in db.scalars(
                select(CourseDemand).where(
                    CourseDemand.user_id == user_id, CourseDemand.course_id.in_(course_ids)
                )
            )
        }
        if course_ids
        else {}
    )
    counts = _demand_counts(db, course_ids)
    return CursorPage(
        items=[_my_demand_out(demands[c.id], counts.get(c.id, 0)) for c in page.items],
        next_cursor=page.next_cursor,
    )
