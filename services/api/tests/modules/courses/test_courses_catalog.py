"""Güncel dönemin ders kataloğu (FR-06, UC-03 ana akış adım 1–2 ve E1)."""

import pytest
from courses_testdata import API, CATALOG_ROWS, TERM_CODE, TERM_NAME
from sqlalchemy import select

from app.modules.courses.models import Course

COURSES = f"{API}/courses"


def _codes(response) -> list[str]:
    return [item["code"] for item in response.json()["items"]]


# --- Liste ---------------------------------------------------------------------------
def test_catalog_lists_active_courses_of_current_term_sorted_by_code(api, load_term) -> None:
    load_term()

    response = api.get(COURSES)

    assert response.status_code == 200
    body = response.json()
    assert body["next_cursor"] is None
    assert [(i["code"], i["name"], i["instructors"]) for i in body["items"]] == [
        ("BLG 101E", "Bilgisayar Mühendisliğine Giriş", ["Ayşe Yılmaz", "Mehmet Öztürk"]),
        ("FIZ 101E", "Fizik I", ["Ali Demir"]),
        ("MAT 103E", "Matematik I", ["Zeynep Kaya"]),
    ]
    assert all(isinstance(i["id"], int) for i in body["items"])


def test_instructor_with_several_sections_is_listed_once(api, load_term) -> None:
    load_term([*CATALOG_ROWS, ("MAT 103E", "Matematik I", "22002", "Zeynep Kaya")])

    item = next(i for i in api.get(COURSES).json()["items"] if i["code"] == "MAT 103E")

    assert item["instructors"] == ["Zeynep Kaya"]


def test_instructors_are_sorted_in_turkish_alphabetical_order(api, load_term) -> None:
    names = [
        "Zeynep Kaya",
        "Şule Er",
        "Ömer Can",
        "Çağrı Ak",
        "Pınar Su",
        "Oğuz Ay",
        "Can Ak",
        "Ali Er",
    ]
    rows = [("MAT 103E", "Matematik I", str(30000 + i), name) for i, name in enumerate(names)]
    load_term(rows)

    item = api.get(COURSES).json()["items"][0]

    assert item["instructors"] == [
        "Ali Er",
        "Can Ak",
        "Çağrı Ak",
        "Oğuz Ay",
        "Ömer Can",
        "Pınar Su",
        "Şule Er",
        "Zeynep Kaya",
    ]


def test_catalog_is_paginated_with_a_cursor(api, load_term) -> None:
    load_term()

    first = api.get(COURSES, params={"limit": 2}).json()
    second = api.get(COURSES, params={"limit": 2, "cursor": first["next_cursor"]}).json()

    assert [i["code"] for i in first["items"]] == ["BLG 101E", "FIZ 101E"]
    assert first["next_cursor"] is not None
    assert [i["code"] for i in second["items"]] == ["MAT 103E"]
    assert second["next_cursor"] is None


def test_courses_of_other_terms_and_deactivated_courses_are_hidden(api, load_term) -> None:
    load_term(term_code="2026-2027-guz", current=False)
    load_term([CATALOG_ROWS[2], CATALOG_ROWS[3]])
    load_term([CATALOG_ROWS[2]])  # FIZ 101E bu dönemden çıkarıldı

    assert _codes(api.get(COURSES)) == ["MAT 103E"]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("BLG 101E", ["BLG 101E"]),
        ("blg101e", ["BLG 101E"]),
        ("101E", ["BLG 101E", "FIZ 101E"]),
        ("matematik", ["MAT 103E"]),
        ("mühendisliğine", ["BLG 101E"]),
        ("  fizik  ", ["FIZ 101E"]),
        ("kimya", []),
    ],
)
def test_catalog_can_be_searched_by_code_or_name(api, load_term, q: str, expected) -> None:
    load_term()

    response = api.get(COURSES, params={"q": q})

    assert response.status_code == 200
    assert _codes(response) == expected


@pytest.mark.parametrize("q", ["%", "_", "\\"])
def test_search_wildcards_are_matched_literally(api, load_term, q: str) -> None:
    load_term()

    assert _codes(api.get(COURSES, params={"q": q})) == []


def test_search_with_pagination_keeps_the_filter(api, load_term) -> None:
    load_term()

    first = api.get(COURSES, params={"q": "101E", "limit": 1}).json()
    second = api.get(
        COURSES, params={"q": "101E", "limit": 1, "cursor": first["next_cursor"]}
    ).json()

    assert [i["code"] for i in first["items"]] == ["BLG 101E"]
    assert [i["code"] for i in second["items"]] == ["FIZ 101E"]
    assert second["next_cursor"] is None


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("yapi", ["YAP 201E"]),
        ("yapı statiği", ["YAP 201E"]),
        ("YAPI", ["YAP 201E"]),
        ("matematik ı", ["MAT 103E"]),
        ("fız 101", ["FIZ 101E"]),
    ],
)
def test_search_treats_dotless_i_as_i(api, load_term, q: str, expected) -> None:
    """MySQL harmanlaması `ı`'yı `i` saymaz (#301); arama iki tarafı da `ı` → `i` çevirir."""
    load_term([*CATALOG_ROWS, ("YAP 201E", "Yapı Statiği", "24001", "Işık Kaya")])

    assert _codes(api.get(COURSES, params={"q": q})) == expected


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"q": "x" * 101}])
def test_invalid_query_parameters_are_rejected(api, load_term, params) -> None:
    load_term()

    response = api.get(COURSES, params=params)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_malformed_cursor_is_rejected(api, load_term) -> None:
    load_term()

    response = api.get(COURSES, params={"cursor": "bozuk"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


# --- UC-03 E1: dönemin ders listesi yok ------------------------------------------------
def test_catalog_without_current_term_says_list_is_not_available(api, db) -> None:
    response = api.get(COURSES)

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "COURSE_LIST_NOT_AVAILABLE"
    assert "henüz yüklenmedi" in error["message"]


def test_term_loaded_but_not_current_is_not_shown(api, load_term) -> None:
    load_term(current=False)

    response = api.get(COURSES)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COURSE_LIST_NOT_AVAILABLE"


# --- Güncel dönem ------------------------------------------------------------------
def test_current_term_is_returned(api, load_term) -> None:
    load_term(term_code="2026-2027-guz", term_name="2026–2027 Güz", current=False)
    load_term()

    response = api.get(f"{COURSES}/terms/current")

    assert response.status_code == 200
    assert response.json() == {"code": TERM_CODE, "name": TERM_NAME}


def test_current_term_without_list_says_not_available(api, db) -> None:
    response = api.get(f"{COURSES}/terms/current")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COURSE_LIST_NOT_AVAILABLE"


# --- Detay -------------------------------------------------------------------------
def test_course_detail_shows_sections_and_term(api, load_term) -> None:
    load_term()
    course_id = _codes_to_ids(api)["BLG 101E"]

    response = api.get(f"{COURSES}/{course_id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": course_id,
        "code": "BLG 101E",
        "name": "Bilgisayar Mühendisliğine Giriş",
        "term": {"code": TERM_CODE, "name": TERM_NAME},
        "sections": [
            {"crn": "21345", "instructor": "Ayşe Yılmaz"},
            {"crn": "21346", "instructor": "Mehmet Öztürk"},
        ],
        # Talep alanları (#91); ayrıntılı testler test_courses_demand.py'de.
        "demand_count": 0,
        "instructor_preferences": [
            {"instructor": "Ayşe Yılmaz", "count": 0},
            {"instructor": "Mehmet Öztürk", "count": 0},
        ],
        "my_demand": None,
    }


def test_course_detail_hides_deactivated_sections(api, load_term) -> None:
    load_term()
    load_term([CATALOG_ROWS[0], *CATALOG_ROWS[2:]])  # 21346 çıkarıldı
    course_id = _codes_to_ids(api)["BLG 101E"]

    sections = api.get(f"{COURSES}/{course_id}").json()["sections"]

    assert sections == [{"crn": "21345", "instructor": "Ayşe Yılmaz"}]


def test_deactivated_course_is_not_found(api, db, load_term) -> None:
    load_term()
    fiz_id = db.scalar(select(Course.id).where(Course.code == "FIZ 101E"))
    load_term(CATALOG_ROWS[:3])

    response = api.get(f"{COURSES}/{fiz_id}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COURSE_NOT_FOUND"


def test_unknown_course_is_not_found(api, load_term) -> None:
    load_term()

    response = api.get(f"{COURSES}/999999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COURSE_NOT_FOUND"


def test_active_course_of_another_term_still_has_a_detail_page(api, db, load_term) -> None:
    # Liste yalnızca güncel dönemi gösterir; eski dönemin topluluğu (#15) derse bağlantı verebilir.
    load_term(term_code="2026-2027-guz", term_name="2026–2027 Güz")
    old_id = db.scalar(select(Course.id).where(Course.code == "FIZ 101E"))
    load_term([CATALOG_ROWS[2]])

    response = api.get(f"{COURSES}/{old_id}")

    assert response.status_code == 200
    assert response.json()["term"] == {"code": "2026-2027-guz", "name": "2026–2027 Güz"}
    assert "FIZ 101E" not in _codes(api.get(COURSES))


def _codes_to_ids(api) -> dict[str, int]:
    return {i["code"]: i["id"] for i in api.get(COURSES).json()["items"]}


# --- Kimlik doğrulama (UC-03 ön koşulu: öğrenci giriş yapmış) -------------------------
@pytest.mark.parametrize("path", ["", "/terms/current", "/1"])
def test_catalog_requires_login(client, db, path: str) -> None:
    response = client.get(f"{COURSES}{path}")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
