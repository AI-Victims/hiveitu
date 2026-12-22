"""#341 (FR-14, FR-17): dilekçe yanıtındaki `signature_threshold` alanı.

Öğrenci "12 / 20 imza" ilerlemesini görebilsin diye geçerli eşik dilekçeyle birlikte döner. Eşik
yalnızca açılmayan ders dilekçesinde anlamlıdır; katalog dilekçesinde ve eşik tanımlı değilken
`null` olur.
"""

import pytest
from fastapi.testclient import TestClient
from petitions_testdata import API, catalog, create, detail, sign, unoffered
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session


def _listed(client: TestClient) -> dict[int, int | None]:
    response = client.get(API)
    assert response.status_code == 200, response.text
    return {item["id"]: item["signature_threshold"] for item in response.json()["items"]}


def test_every_response_of_an_unoffered_petition_has_the_threshold(
    as_creator, signers, set_threshold
) -> None:
    set_threshold(20)

    created = create(as_creator, unoffered())
    signed = sign(signers[0][1], created["id"])

    assert created["signature_threshold"] == 20
    assert signed["signature_threshold"] == 20
    assert detail(signers[1][1], created["id"])["signature_threshold"] == 20
    assert _listed(signers[1][1]) == {created["id"]: 20}


def test_the_threshold_is_null_when_it_is_not_set(as_creator) -> None:
    """UC-06 E1."""
    petition = create(as_creator, unoffered())

    assert petition["signature_threshold"] is None
    assert detail(as_creator, petition["id"])["signature_threshold"] is None
    assert _listed(as_creator) == {petition["id"]: None}


def test_the_current_admin_value_is_returned(db: Session, as_creator, set_threshold) -> None:
    """FR-46: yöneticinin değeri ayarın önündedir ve sonraki okumada hemen görünür."""
    from app.modules.petitions.public import set_signature_threshold

    set_threshold(50)
    petition = create(as_creator, unoffered())
    assert petition["signature_threshold"] == 50

    set_signature_threshold(db, 30)

    assert detail(as_creator, petition["id"])["signature_threshold"] == 30


@pytest.mark.parametrize("kind", ["quota_increase", "new_section"])
def test_catalog_petitions_have_no_threshold(as_creator, courses, set_threshold, kind) -> None:
    set_threshold(20)

    petition = create(as_creator, catalog(courses["BLG 101E"], kind))

    assert petition["signature_threshold"] is None
    assert detail(as_creator, petition["id"])["signature_threshold"] is None


def test_the_threshold_stays_after_the_community_is_opened(
    as_creator, signers, set_threshold
) -> None:
    """Eşik sonradan değişebilir; ulaşıldığını `community_id` gösterir."""
    set_threshold(1)
    petition = create(as_creator, unoffered())
    assert sign(signers[0][1], petition["id"])["community_id"] is not None

    set_threshold(20)

    after = detail(as_creator, petition["id"])
    assert after["community_id"] is not None
    assert (after["signature_count"], after["signature_threshold"]) == (1, 20)


def test_a_mixed_list_reads_the_threshold_once(
    db_engine: Engine, as_creator, courses, set_threshold
) -> None:
    set_threshold(20)
    first = create(as_creator, unoffered())
    second = create(as_creator, unoffered("BLG 998E", "Kuantum Ağları"))
    course = create(as_creator, catalog(courses["BLG 101E"]))
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    event.listen(db_engine, "before_cursor_execute", record)
    try:
        listed = _listed(as_creator)
    finally:
        event.remove(db_engine, "before_cursor_execute", record)

    assert listed == {first["id"]: 20, second["id"]: 20, course["id"]: None}
    assert len([s for s in statements if "petitions_settings" in s]) == 1


def test_the_contract_marks_the_field_required_and_nullable(openapi_schema) -> None:
    schema = openapi_schema["components"]["schemas"]["PetitionOut"]

    assert "signature_threshold" in schema["required"]
    types = {option["type"] for option in schema["properties"]["signature_threshold"]["anyOf"]}
    assert types == {"integer", "null"}
