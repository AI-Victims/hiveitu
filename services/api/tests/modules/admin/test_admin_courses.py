"""T-12.1 (#34): CSV ile ders yükleme ve güncel dönem (FR-44, ADR-0011 §3.5).

Ayrıştırma ve yükleme kuralları courses testlerindedir; burada uç ve rapor denenir.
"""

import pytest
from admin_testdata import ADMIN_API, API, ROWS, TERM_CODE, TERM_NAME, error, make_csv

from app.modules.courses.public import MAX_CSV_BYTES, REQUIRED_COLUMNS

IMPORT = f"{ADMIN_API}/courses/import"


def _import(api, admin, data: bytes, **fields: str):
    return api.post(
        IMPORT,
        data={"term_code": TERM_CODE, "term_name": TERM_NAME, **fields},
        files={"file": ("dersler.csv", data, "text/csv")},
        headers=admin.headers,
    )


def _set_current(api, admin, term_code: object):
    return api.put(
        f"{ADMIN_API}/terms/current", json={"term_code": term_code}, headers=admin.headers
    )


def _catalog(api, admin) -> list[str]:
    response = api.get(f"{API}/courses", headers=admin.headers)
    assert response.status_code == 200, response.text
    return [c["code"] for c in response.json()["items"]]


def _report(courses: int, sections: int, skipped: list[dict] | None = None) -> dict:
    return {
        "term_code": TERM_CODE,
        "courses_loaded": courses,
        "sections_loaded": sections,
        "courses_deactivated": 0,
        "sections_deactivated": 0,
        "skipped_rows": skipped or [],
    }


def test_valid_file_is_loaded_and_made_current(api, admin) -> None:
    response = _import(api, admin, make_csv(*ROWS), make_current="true")

    assert response.status_code == 200, response.text
    assert response.json() == _report(2, 2)
    assert _catalog(api, admin) == ["BLG 101E", "MAT 103E"]


def test_loading_does_not_change_the_current_term_by_default(api, admin) -> None:
    _import(api, admin, make_csv(*ROWS), make_current="true")

    other = _import(api, admin, make_csv(ROWS[0]), term_code="2027-guz", term_name="2027 Güz")

    assert other.status_code == 200
    current = api.get(f"{API}/courses/terms/current", headers=admin.headers).json()
    assert current["code"] == TERM_CODE


def test_invalid_rows_are_listed_with_the_reason_and_the_rest_is_loaded(api, admin) -> None:
    data = make_csv(ROWS[0], "XYZ,Bozuk Kod,30001,Ali Demir", "MAT 103E,Matematik I,,Zeynep Kaya")

    response = _import(api, admin, data, make_current="true")

    assert response.json() == _report(
        1,
        1,
        [
            {"line": 3, "reason": "Geçersiz ders kodu: 'XYZ'."},
            {"line": 4, "reason": "Boş alan: crn."},
        ],
    )
    assert _catalog(api, admin) == ["BLG 101E"]


def test_wrong_columns_reject_the_whole_file_and_show_the_expected_ones(api, admin) -> None:
    data = make_csv("BLG 101E,Giriş,21345", header="kod,ad,crn")

    response = _import(api, admin, data)

    assert error(response) == (422, "CSV_INVALID")
    details = response.json()["error"]["details"]
    assert details["expected_columns"] == list(REQUIRED_COLUMNS)
    assert details["missing_columns"] == ["course_code", "course_name", "instructor"]
    assert error(_set_current(api, admin, TERM_CODE)) == (404, "TERM_NOT_FOUND")


def test_uploading_the_same_file_again_changes_nothing(api, admin) -> None:
    data = make_csv(*ROWS)
    first = _import(api, admin, data, make_current="true")
    before = api.get(f"{API}/courses", headers=admin.headers).json()

    again = _import(api, admin, data, make_current="true")

    assert again.json() == first.json() == _report(2, 2)
    assert api.get(f"{API}/courses", headers=admin.headers).json() == before


def test_a_file_without_a_valid_row_reports_and_keeps_the_current_term(api, admin) -> None:
    """Yeni dönem hiç açılmaz; `make_current` raporu 404 ile gizlememeli."""
    _import(api, admin, make_csv(*ROWS), make_current="true")

    response = _import(
        api, admin, make_csv("XYZ,Bozuk,1,Ali"), term_code="2027-guz", make_current="true"
    )

    assert response.status_code == 200
    assert (response.json()["courses_loaded"], len(response.json()["skipped_rows"])) == (0, 1)
    assert _catalog(api, admin) == ["BLG 101E", "MAT 103E"]


def test_too_large_file_is_rejected(api, admin) -> None:
    response = _import(api, admin, b"x" * (MAX_CSV_BYTES + 1))

    assert error(response) == (422, "CSV_INVALID")
    assert "2 MB" in response.json()["error"]["message"]
    assert response.json()["error"]["details"]["expected_columns"] == list(REQUIRED_COLUMNS)


def test_a_far_too_large_body_is_rejected_before_it_is_read(api) -> None:
    """Form gövdesi giriş kontrolünden önce okunur; kimliksiz istek sınırsız veri yazdıramasın."""
    data = b"x" * (MAX_CSV_BYTES + 1024 * 1024)

    response = api.post(IMPORT, files={"file": ("dersler.csv", data, "text/csv")})

    assert error(response) == (422, "CSV_INVALID")


def test_missing_fields_and_blank_term_are_rejected(api, admin) -> None:
    fields = {"term_code": TERM_CODE, "term_name": TERM_NAME}
    no_file = api.post(IMPORT, data=fields, headers=admin.headers)
    bad_flag = _import(api, admin, make_csv(*ROWS), make_current="belki")
    blank_term = _import(api, admin, make_csv(*ROWS), term_code="  ")

    assert error(no_file) == (422, "VALIDATION_ERROR")
    assert error(bad_flag) == (422, "VALIDATION_ERROR")
    assert error(blank_term) == (422, "TERM_INVALID")


# --- Güncel dönem --------------------------------------------------------------------------------
def test_set_current_term(api, admin) -> None:
    _import(api, admin, make_csv(*ROWS), make_current="true")
    _import(api, admin, make_csv(ROWS[0]), term_code="2027-guz", term_name="2027 Güz")

    response = _set_current(api, admin, " 2027-guz ")

    assert response.status_code == 200
    assert response.json() == {"term_code": "2027-guz"}
    assert _catalog(api, admin) == ["BLG 101E"]


def test_unknown_current_term_is_not_found(api, admin) -> None:
    assert error(_set_current(api, admin, "yok")) == (404, "TERM_NOT_FOUND")


@pytest.mark.parametrize("term_code", ["", "   ", None])
def test_invalid_current_term_is_rejected(api, admin, term_code) -> None:
    assert error(_set_current(api, admin, term_code)) == (422, "VALIDATION_ERROR")
