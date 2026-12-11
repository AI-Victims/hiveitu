"""T-04.1 (#17): dilekçe oluşturma, listeleme ve yetki (FR-13, NFR-01).

Dilekçe türleri: katalog dersi için kontenjan artırma (`quota_increase`) ve yeni şube
(`new_section`); katalogda olmayan ders için açılmayan ders (`unoffered_course`, kod + ad +
gerekçe). Oluşturan kişi otomatik imzalamaz (#17 karar 1). Aynı normalize kodla ikinci açılmayan
ders dilekçesi `409 PETITION_DUPLICATE_COURSE` alır (#17 karar 4).
"""

import pytest
from fastapi.testclient import TestClient
from petitions_testdata import API, ClientFor, catalog, create, error_code, sign, unoffered
from sqlalchemy.orm import Session

from app.modules.users.public import Role, set_user_roles


def _without_student_role(client_for, user, db: Session) -> TestClient:
    """Rolü değiştirip istemciyi sonra kurar: istemci rolleri kurulduğu anda okur."""
    set_user_roles(db, user.id, [Role.ADMIN])
    db.commit()
    db.refresh(user)
    return client_for(user)


# --- Kimlik ve rol -----------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", API),
        ("post", API),
        ("get", f"{API}/1"),
        ("put", f"{API}/1/signature"),
        ("delete", f"{API}/1/signature"),
    ],
)
def test_every_endpoint_needs_a_login(client: TestClient, db: Session, method, path) -> None:
    response = client.request(method, path, json={})

    assert response.status_code == 401
    assert error_code(response) == "UNAUTHORIZED"


@pytest.mark.parametrize(("method", "path"), [("put", "/signature"), ("delete", "/signature")])
def test_signing_needs_the_student_role(
    as_creator, client_for: ClientFor, creator, db: Session, method, path
) -> None:
    """Rol kontrolü servisten önce gelir: kaldırılırsa imza 200/204 döner."""
    petition = create(as_creator, unoffered())
    client = _without_student_role(client_for, creator, db)

    response = client.request(method, f"{API}/{petition['id']}{path}")

    assert response.status_code == 403, response.text
    assert error_code(response) == "FORBIDDEN"


def test_creating_needs_the_student_role(client_for: ClientFor, creator, db: Session) -> None:
    client = _without_student_role(client_for, creator, db)

    response = client.post(API, json=unoffered())

    assert response.status_code == 403, response.text
    assert error_code(response) == "FORBIDDEN"


def test_reading_needs_only_a_login(
    as_creator, client_for: ClientFor, make_user, db: Session
) -> None:
    petition = create(as_creator, unoffered())
    admin = client_for(make_user(Role.ADMIN))

    assert admin.get(API).status_code == 200
    assert admin.get(f"{API}/{petition['id']}").status_code == 200


# --- Oluşturma (FR-13) -------------------------------------------------------------------------
def test_student_opens_an_unoffered_course_petition(as_creator, creator) -> None:
    petition = create(as_creator, unoffered())

    assert petition["type"] == "unoffered_course"
    assert petition["course_id"] is None
    assert petition["course_code"] == "BLG 999E"
    assert petition["course_name"] == "Kuantum Hesaplama"
    assert petition["title"] == "BLG 999E açılsın"
    assert petition["body"].startswith("Bu ders bölümde")
    assert petition["creator"] == {"id": creator.id, "full_name": "Ayşe Açan"}
    assert petition["community_id"] is None
    assert petition["created_at"]


@pytest.mark.parametrize("kind", ["quota_increase", "new_section"])
def test_student_opens_a_catalog_petition(as_creator, courses, kind: str) -> None:
    petition = create(as_creator, catalog(courses["BLG 101E"], kind))

    assert petition["type"] == kind
    assert petition["course_id"] == courses["BLG 101E"]
    # Kod ve ad katalogdan gelir; liste ve topluluk görünümü bunları gösterir.
    assert petition["course_code"] == "BLG 101E"
    assert petition["course_name"] == "Bilgisayar Mühendisliğine Giriş"


def test_creator_does_not_sign_automatically(as_creator) -> None:
    """#17 karar 1."""
    petition = create(as_creator, unoffered())

    assert petition["signature_count"] == 0
    assert petition["my_signature"] is False


@pytest.mark.parametrize(("raw", "normalized"), [("blg 999e", "BLG 999E"), ("BLG999E", "BLG 999E")])
def test_unoffered_course_code_is_normalized(as_creator, raw: str, normalized: str) -> None:
    assert create(as_creator, unoffered(code=raw))["course_code"] == normalized


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(unoffered(course_id=1), id="unoffered-with-course-id"),
        pytest.param(unoffered(course_name=""), id="unoffered-without-name"),
        pytest.param(unoffered(code="999"), id="unoffered-invalid-code"),
        pytest.param({**unoffered(), "course_code": None}, id="unoffered-without-code"),
        pytest.param(catalog(1, course_code="BLG 101E"), id="catalog-with-code"),
        pytest.param({**catalog(1), "course_id": None}, id="catalog-without-course"),
        pytest.param(unoffered(type="dean_complaint"), id="unknown-type"),
        pytest.param(unoffered(title=""), id="empty-title"),
        pytest.param(unoffered(title="x" * 201), id="long-title"),
        pytest.param(unoffered(body="   "), id="blank-body"),
    ],
)
def test_invalid_petition_is_rejected(as_creator, payload: dict) -> None:
    response = as_creator.post(API, json=payload)

    assert response.status_code == 422, response.text


@pytest.mark.parametrize("course", ["FIZ 101E", None])
def test_catalog_petition_needs_an_active_course(as_creator, courses, course) -> None:
    course_id = courses[course] if course else max(courses.values()) + 1000

    response = as_creator.post(API, json=catalog(course_id))

    assert response.status_code == 404, response.text
    assert error_code(response) == "COURSE_NOT_FOUND"


@pytest.mark.parametrize("code", ["BLG 999E", "blg999e"])
def test_second_unoffered_petition_for_the_same_code_conflicts(
    as_creator, client_for, make_user, code: str
) -> None:
    """#17 karar 4: iki dilekçe aynı kod için iki ayrı topluluk açamasın."""
    first = create(as_creator, unoffered())
    other = client_for(make_user())

    response = other.post(API, json=unoffered(code=code, name="Başka Ad"))

    assert response.status_code == 409, response.text
    assert error_code(response) == "PETITION_DUPLICATE_COURSE"
    assert [p["id"] for p in other.get(API).json()["items"]] == [first["id"]]


def test_other_codes_and_catalog_courses_are_not_duplicates(as_creator, courses) -> None:
    create(as_creator, unoffered())
    create(as_creator, unoffered(code="BLG 998E", name="Başka Ders"))
    create(as_creator, catalog(courses["BLG 101E"]))
    create(as_creator, catalog(courses["BLG 101E"], "new_section"))


# --- Liste ve ayrıntı --------------------------------------------------------------------------
def test_list_is_newest_first_and_paginated(as_creator) -> None:
    ids = [create(as_creator, unoffered(code=f"BLG 99{i}E"))["id"] for i in range(3)]

    first = as_creator.get(API, params={"limit": 2}).json()
    second = as_creator.get(API, params={"limit": 2, "cursor": first["next_cursor"]}).json()

    assert [p["id"] for p in first["items"]] == [ids[2], ids[1]]
    assert [p["id"] for p in second["items"]] == [ids[0]]
    assert second["next_cursor"] is None


def test_list_filters_by_course_for_the_community_view(as_creator, courses) -> None:
    """FR-13: dilekçe dersin topluluğunda da görünür (`?course_id=`)."""
    blg = create(as_creator, catalog(courses["BLG 101E"]))
    create(as_creator, catalog(courses["MAT 103E"]))
    create(as_creator, unoffered())

    items = as_creator.get(API, params={"course_id": courses["BLG 101E"]}).json()["items"]

    assert [p["id"] for p in items] == [blg["id"]]


def test_list_filters_by_type(as_creator, courses) -> None:
    create(as_creator, catalog(courses["BLG 101E"]))
    proposal = create(as_creator, unoffered())

    items = as_creator.get(API, params={"type": "unoffered_course"}).json()["items"]

    assert [p["id"] for p in items] == [proposal["id"]]


def test_list_and_detail_show_the_callers_own_signature(as_creator, signers) -> None:
    petition = create(as_creator, unoffered())
    (_, signer), (_, other) = signers[0], signers[1]
    sign(signer, petition["id"])

    assert signer.get(API).json()["items"][0]["my_signature"] is True
    assert other.get(API).json()["items"][0]["my_signature"] is False
    assert signer.get(f"{API}/{petition['id']}").json()["my_signature"] is True
    assert other.get(f"{API}/{petition['id']}").json()["signature_count"] == 1


def test_unknown_petition_is_404(as_creator) -> None:
    response = as_creator.get(f"{API}/999999")

    assert response.status_code == 404
    assert error_code(response) == "PETITION_NOT_FOUND"
