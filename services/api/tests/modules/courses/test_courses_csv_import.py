"""Dönem ders listesinin CSV ile yüklenmesi (FR-44, ADR-0011, UC-16 E1).

Yönetici ucu #34'te; burada `courses.public.import_course_csv` doğrudan test edilir.
"""

from datetime import UTC, datetime

import pymysql
import pytest
from courses_testdata import CATALOG_ROWS, EXPECTED_COLUMNS, TERM_CODE, TERM_NAME, make_csv
from sqlalchemy import Engine, delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.courses import service
from app.modules.courses.models import Course, Section, Term
from app.modules.courses.public import (
    MAX_CSV_BYTES,
    find_active_course_by_code,
    get_course,
    import_course_csv,
    set_current_term,
)


def _import(db: Session, data: bytes, term_code: str = TERM_CODE):
    return import_course_csv(db, term_code=term_code, term_name=TERM_NAME, data=data)


def _active_courses(db: Session, term_code: str = TERM_CODE) -> dict[str, str]:
    rows = db.execute(
        select(Course.code, Course.name)
        .join(Term, Course.term_id == Term.id)
        .where(Term.code == term_code, Course.is_active.is_(True))
    ).all()
    return dict(rows)


def _active_sections(db: Session, term_code: str = TERM_CODE) -> dict[str, tuple[str, str]]:
    """crn → (ders kodu, eğitmen)"""
    rows = db.execute(
        select(Section.crn, Course.code, Section.instructor)
        .join(Course, Section.course_id == Course.id)
        .join(Term, Section.term_id == Term.id)
        .where(Term.code == term_code, Section.is_active.is_(True))
    ).all()
    return {crn: (code, instructor) for crn, code, instructor in rows}


def _assert_csv_invalid(exc: pytest.ExceptionInfo[AppError]) -> AppError:
    err = exc.value
    assert err.status_code == 422
    assert err.code == "CSV_INVALID"
    assert err.details["expected_columns"] == EXPECTED_COLUMNS
    return err


# --- Geçerli dosyalar --------------------------------------------------------------
def test_valid_file_loads_courses_and_sections(db) -> None:
    report = _import(db, make_csv(CATALOG_ROWS))

    assert report.term_code == TERM_CODE
    assert report.courses_loaded == 3
    assert report.sections_loaded == 4
    assert report.skipped_rows == []
    assert _active_courses(db) == {
        "BLG 101E": "Bilgisayar Mühendisliğine Giriş",
        "MAT 103E": "Matematik I",
        "FIZ 101E": "Fizik I",
    }
    assert _active_sections(db) == {
        "21345": ("BLG 101E", "Ayşe Yılmaz"),
        "21346": ("BLG 101E", "Mehmet Öztürk"),
        "22001": ("MAT 103E", "Zeynep Kaya"),
        "23010": ("FIZ 101E", "Ali Demir"),
    }
    term = db.scalars(select(Term).where(Term.code == TERM_CODE)).one()
    assert term.name == TERM_NAME


def test_header_matches_any_case_and_order_and_ignores_extra_columns(db) -> None:
    header = ("Instructor", "CRN", "Kontenjan", "COURSE_NAME", "Course_Code")
    rows = [("Zeynep Kaya", "22001", "60", "Matematik I", "MAT 103E")]

    report = _import(db, make_csv(rows, header=header))

    assert report.skipped_rows == []
    assert _active_sections(db) == {"22001": ("MAT 103E", "Zeynep Kaya")}


def test_semicolon_separated_file_is_accepted(db) -> None:
    # Türkçe Excel "CSV UTF-8" kaydında ayraç `;` olur (ADR-0011 §1.2).
    report = _import(db, make_csv(CATALOG_ROWS, delimiter=";"))

    assert report.sections_loaded == 4
    assert report.skipped_rows == []


def test_utf8_file_with_bom_is_accepted(db) -> None:
    _import(db, make_csv(CATALOG_ROWS, bom=True))

    assert _active_courses(db)["BLG 101E"] == "Bilgisayar Mühendisliğine Giriş"
    assert _active_sections(db)["21346"] == ("BLG 101E", "Mehmet Öztürk")


def test_quoted_values_and_surrounding_spaces_are_handled(db) -> None:
    rows = [("  MAT 103E ", '"Matematik I, İleri"', " 22001 ", "  Zeynep   Kaya ")]

    _import(db, make_csv(rows))

    assert _active_courses(db) == {"MAT 103E": "Matematik I, İleri"}
    assert _active_sections(db) == {"22001": ("MAT 103E", "Zeynep Kaya")}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("blg101e", "BLG 101E"),
        ("BLG101E", "BLG 101E"),
        ("mat 103e", "MAT 103E"),
        ("ITB 113", "ITB 113"),
    ],
)
def test_course_code_is_normalized(db, raw: str, expected: str) -> None:
    _import(db, make_csv([(raw, "Ders", "30000", "Eğitmen")]))

    assert list(_active_courses(db)) == [expected]


# --- Dosya seviyesi hatalar: hiçbir şey yüklenmez -----------------------------------------
def _nothing_loaded(db: Session) -> bool:
    return db.scalars(select(Term).where(Term.code == TERM_CODE)).first() is None


def test_windows_1254_file_is_rejected_with_save_as_hint(db) -> None:
    data = make_csv(CATALOG_ROWS, encoding="cp1254")

    with pytest.raises(AppError) as exc:
        _import(db, data)

    err = _assert_csv_invalid(exc)
    assert "CSV UTF-8" in err.message
    assert _nothing_loaded(db)


def test_missing_columns_reject_the_whole_file(db) -> None:
    data = make_csv([("BLG 101E", "Bilgisayar")], header=("course_code", "course_name"))

    with pytest.raises(AppError) as exc:
        _import(db, data)

    err = _assert_csv_invalid(exc)
    assert err.details["missing_columns"] == ["crn", "instructor"]
    assert "crn" in err.message and "instructor" in err.message
    assert _nothing_loaded(db)


@pytest.mark.parametrize(
    "data", [b"", b"\xef\xbb\xbf", make_csv([])], ids=["bos", "yalniz-bom", "yalniz-baslik"]
)
def test_empty_file_is_rejected(db, data: bytes) -> None:
    # Yalnızca başlık içeren bir dosya kabul edilseydi dönemin tüm dersleri pasifleşirdi.
    with pytest.raises(AppError) as exc:
        _import(db, data)

    _assert_csv_invalid(exc)
    assert _nothing_loaded(db)


def test_file_larger_than_limit_is_rejected(db) -> None:
    data = make_csv(CATALOG_ROWS) + b"#" * MAX_CSV_BYTES

    with pytest.raises(AppError) as exc:
        _import(db, data)

    err = _assert_csv_invalid(exc)
    assert "2 MB" in err.message
    assert _nothing_loaded(db)


# --- Satır seviyesi hatalar: satır atlanır, diğerleri yüklenir -------------------------
def test_invalid_rows_are_skipped_with_line_and_reason(db) -> None:
    rows = [
        ("BLG 101E", "Bilgisayar Mühendisliğine Giriş", "21345", "Ayşe Yılmaz"),  # satır 2
        ("BLG 102E", "", "21350", "Ali Demir"),  # 3: boş ad
        ("XYZ", "Geçersiz Ders", "21351", "Ali Demir"),  # 4: geçersiz kod
        ("MAT 103E", "Matematik I", "22a01", "Zeynep Kaya"),  # 5: geçersiz CRN
        ("FIZ 101E", "Fizik I", "21345", "Ali Demir"),  # 6: CRN satır 2'de geçti
        ("FIZ 101E", "Fizik I", "23010", ""),  # 7: boş eğitmen
        ("KIM 101E", "Kimya", "24001", "Can Ak"),  # 8: geçerli
    ]

    report = _import(db, make_csv(rows))

    skipped = {row.line: row.reason for row in report.skipped_rows}
    assert sorted(skipped) == [3, 4, 5, 6, 7]
    assert "course_name" in skipped[3]
    assert "XYZ" in skipped[4]
    assert "22a01" in skipped[5]
    assert "21345" in skipped[6] and "2" in skipped[6]
    assert "instructor" in skipped[7]
    assert report.sections_loaded == 2
    assert report.courses_loaded == 2
    assert _active_sections(db) == {
        "21345": ("BLG 101E", "Ayşe Yılmaz"),
        "24001": ("KIM 101E", "Can Ak"),
    }


def test_too_long_values_are_skipped(db) -> None:
    rows = [
        ("BLG 101E", "x" * 201, "21345", "Ayşe Yılmaz"),
        ("MAT 103E", "Matematik I", "22001", "y" * 121),
        ("FIZ 101E", "Fizik I", "12345678901", "Ali Demir"),
    ]

    report = _import(db, make_csv(rows))

    assert [row.line for row in report.skipped_rows] == [2, 3, 4]
    assert report.sections_loaded == 0


def test_file_where_every_row_is_invalid_loads_nothing_and_keeps_previous_catalog(db) -> None:
    _import(db, make_csv(CATALOG_ROWS))

    report = _import(db, make_csv([("XYZ", "Geçersiz", "1", "Biri")]))

    assert [row.line for row in report.skipped_rows] == [2]
    assert report.sections_loaded == 0
    assert report.courses_deactivated == 0
    assert len(_active_sections(db)) == 4


# --- Tekrar yükleme (ADR-0011 §3) -----------------------------------------------------
def test_reupload_updates_names_and_instructors(db) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    rows = [
        ("BLG 101E", "Bilgisayar Mühendisliğine Giriş (Güncel)", "21345", "Ayşe Yılmaz"),
        ("BLG 101E", "Bilgisayar Mühendisliğine Giriş (Güncel)", "21346", "Can Ak"),
        *CATALOG_ROWS[2:],
    ]

    _import(db, make_csv(rows))

    assert _active_courses(db)["BLG 101E"] == "Bilgisayar Mühendisliğine Giriş (Güncel)"
    assert _active_sections(db)["21346"] == ("BLG 101E", "Can Ak")
    assert len(db.scalars(select(Course).where(Course.code == "BLG 101E")).all()) == 1


def test_reupload_deactivates_missing_rows_and_reactivates_them_later(db) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    blg_id = db.scalar(select(Course.id).where(Course.code == "BLG 101E"))
    without_blg_and_fiz = [CATALOG_ROWS[2]]

    report = _import(db, make_csv(without_blg_and_fiz))

    assert report.courses_deactivated == 2
    assert report.sections_deactivated == 3
    assert _active_courses(db) == {"MAT 103E": "Matematik I"}
    # Silinmedi: talep ve topluluk bu satıra bağlı kalır (ADR-0011 §3.2).
    assert db.get(Course, blg_id) is not None

    _import(db, make_csv(CATALOG_ROWS))

    assert set(_active_courses(db)) == {"BLG 101E", "MAT 103E", "FIZ 101E"}
    assert db.scalar(select(Course.id).where(Course.code == "BLG 101E")) == blg_id
    assert len(_active_sections(db)) == 4


def test_section_moved_to_another_course_follows_the_new_course(db) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    rows = [
        *CATALOG_ROWS[:1],
        ("MAT 103E", "Matematik I", "21346", "Mehmet Öztürk"),
        *CATALOG_ROWS[2:],
    ]

    _import(db, make_csv(rows))

    assert _active_sections(db)["21346"] == ("MAT 103E", "Mehmet Öztürk")


def test_blank_lines_between_rows_are_ignored(db) -> None:
    data = make_csv([CATALOG_ROWS[0], ("", "", "", ""), CATALOG_ROWS[2]]) + b"\r\n\r\n"

    report = _import(db, data)

    assert report.skipped_rows == []
    assert report.sections_loaded == 2


def test_reupload_updates_the_term_name(db) -> None:
    _import(db, make_csv(CATALOG_ROWS))

    import_course_csv(db, term_code=TERM_CODE, term_name="Bahar 2027", data=make_csv(CATALOG_ROWS))

    assert db.scalar(select(Term.name).where(Term.code == TERM_CODE)) == "Bahar 2027"


@pytest.mark.parametrize(
    ("term_code", "term_name"),
    [
        ("x" * 33, TERM_NAME),
        ("", TERM_NAME),
        ("   ", TERM_NAME),
        (TERM_CODE, "y" * 65),
        (TERM_CODE, ""),
    ],
    ids=["uzun-kod", "bos-kod", "bosluk-kod", "uzun-ad", "bos-ad"],
)
def test_invalid_term_code_or_name_is_rejected(db, term_code: str, term_name: str) -> None:
    # #34'teki yönetici ucu kendi şemasında da doğrular; burada 500 yerine 422 döner.
    with pytest.raises(AppError) as exc:
        import_course_csv(db, term_code=term_code, term_name=term_name, data=make_csv(CATALOG_ROWS))

    assert exc.value.status_code == 422
    assert exc.value.code == "TERM_INVALID"
    assert db.scalar(select(func.count()).select_from(Term)) == 0


RACE_TERM = "eszamanli-yukleme-test"


def test_concurrent_upload_of_the_same_new_term_returns_409(db, db_engine: Engine) -> None:
    # Çift tıklama: ilk yükleme dönemi bizden önce commit eder. Bu oturum onu görmez
    # (InnoDB anlık görüntüsü) ve aynı dönemi eklemeye çalışır: tekil kısıt 500 vermemeli.
    db.scalar(select(func.count()).select_from(Term))  # anlık görüntüyü başlatır
    with db_engine.begin() as other:
        other.execute(
            insert(Term).values(
                code=RACE_TERM, name=TERM_NAME, is_current=False, created_at=datetime.now(UTC)
            )
        )
    try:
        with pytest.raises(AppError) as exc:
            _import(db, make_csv(CATALOG_ROWS), term_code=RACE_TERM)

        assert exc.value.status_code == 409
        assert exc.value.code == "CATALOG_IMPORT_CONFLICT"
        assert "tekrar deneyin" in exc.value.message
    finally:
        with db_engine.begin() as other:
            other.execute(delete(Term).where(Term.code == RACE_TERM))


def test_terms_are_independent(db) -> None:
    _import(db, make_csv(CATALOG_ROWS), term_code="2026-2027-guz")

    _import(db, make_csv([CATALOG_ROWS[2]]), term_code=TERM_CODE)

    assert len(_active_courses(db, "2026-2027-guz")) == 3
    assert list(_active_courses(db, TERM_CODE)) == ["MAT 103E"]


def test_failure_midway_keeps_the_previous_catalog(db, monkeypatch: pytest.MonkeyPatch) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    calls = 0
    original = service._upsert_section

    def failing_upsert(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("yükleme yarıda kesildi (test)")
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "_upsert_section", failing_upsert)
    rows = [(code, f"{name} (Yeni)", crn, "Yeni Eğitmen") for code, name, crn, _ in CATALOG_ROWS]

    with pytest.raises(RuntimeError):
        _import(db, make_csv(rows))
    # Aynı oturumda sonradan yapılan bir commit yarım kalan değişiklikleri yazmamalı.
    monkeypatch.undo()
    db.commit()

    assert _active_courses(db)["BLG 101E"] == "Bilgisayar Mühendisliğine Giriş"
    assert _active_sections(db)["21345"] == ("BLG 101E", "Ayşe Yılmaz")


def test_integrity_error_other_than_a_duplicate_is_not_a_409(
    db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Yalnızca yinelenen anahtar (`1062`) eşzamanlı yüklemedir (ADR-0014 §2.3, #178).

    Başka bir bütünlük hatası (ör. `1452`, yabancı anahtar) bir hatadır: 409 "tekrar deneyin"
    ile gizlenmemeli, 500 olarak görünmeli. Önceki katalog yine korunur.
    """
    _import(db, make_csv(CATALOG_ROWS))

    def broken_upsert(*args, **kwargs):
        raise IntegrityError(
            "INSERT INTO courses_sections ...",
            {},
            pymysql.err.IntegrityError(1452, "Cannot add or update a child row (test)"),
        )

    monkeypatch.setattr(service, "_upsert_section", broken_upsert)
    rows = [(code, f"{name} (Yeni)", crn, "Yeni Eğitmen") for code, name, crn, _ in CATALOG_ROWS]

    with pytest.raises(IntegrityError) as exc:
        _import(db, make_csv(rows))

    assert exc.value.orig.args[0] == 1452
    monkeypatch.undo()
    db.commit()
    assert _active_courses(db)["BLG 101E"] == "Bilgisayar Mühendisliğine Giriş"


# --- Güncel dönem ve diğer modüllere açık fonksiyonlar ----------------------------------
def test_only_one_term_is_current(db) -> None:
    _import(db, make_csv(CATALOG_ROWS), term_code="2026-2027-guz")
    _import(db, make_csv(CATALOG_ROWS), term_code=TERM_CODE)

    set_current_term(db, "2026-2027-guz")
    set_current_term(db, TERM_CODE)

    current = db.scalars(select(Term.code).where(Term.is_current.is_(True))).all()
    assert current == [TERM_CODE]


def test_setting_an_unknown_term_as_current_fails(db) -> None:
    with pytest.raises(AppError) as exc:
        set_current_term(db, "yok")

    assert exc.value.status_code == 404
    assert exc.value.code == "TERM_NOT_FOUND"


def test_get_course_returns_a_reference_or_none(db) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    course_id = db.scalar(select(Course.id).where(Course.code == "MAT 103E"))

    ref = get_course(db, course_id)

    assert ref is not None
    assert (ref.id, ref.code, ref.name, ref.is_active) == (
        course_id,
        "MAT 103E",
        "Matematik I",
        True,
    )
    assert ref.term_code == TERM_CODE
    assert get_course(db, course_id + 10_000) is None


@pytest.mark.parametrize("raw", ["MAT 103E", "mat103e", "  mat   103e "])
def test_active_course_is_found_by_its_normalized_code(db, raw: str) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    set_current_term(db, TERM_CODE)

    ref = find_active_course_by_code(db, raw)

    assert ref is not None
    assert (ref.code, ref.term_code, ref.is_active) == ("MAT 103E", TERM_CODE, True)


@pytest.mark.parametrize("raw", ["MAT 999E", "103", ""])
def test_unknown_or_invalid_code_finds_no_course(db, raw: str) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    set_current_term(db, TERM_CODE)

    assert find_active_course_by_code(db, raw) is None


def test_inactive_course_is_not_found_by_code(db) -> None:
    _import(db, make_csv(CATALOG_ROWS))
    set_current_term(db, TERM_CODE)
    db.execute(update(Course).where(Course.code == "MAT 103E").values(is_active=False))

    assert find_active_course_by_code(db, "MAT 103E") is None


def test_course_of_another_term_is_not_found_by_code(db) -> None:
    """Yalnızca güncel dönem sayılır (#159): eski dönemde açılmış ders bu dönem açılmıyor olabilir."""
    _import(db, make_csv(CATALOG_ROWS))

    assert find_active_course_by_code(db, "MAT 103E") is None
