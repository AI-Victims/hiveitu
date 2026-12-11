"""T-04.1 (#17): imza ve imzayı geri çekme (FR-14, UC-05 E2 ve A2).

Bir öğrenci bir dilekçeyi yalnızca bir kez imzalar; ikinci imza `409 PETITION_ALREADY_SIGNED`
alır ve sayı değişmez. Geri çekme sayıyı bir azaltır; imza yokken geri çekme `204` döner ve
hiçbir şeyi değiştirmez (#17 karar 2).
"""

import pytest
from petitions_testdata import API, catalog, create, detail, error_code, sign, unoffered, withdraw


@pytest.fixture
def petition(as_creator) -> dict:
    return create(as_creator, unoffered())


def test_signing_counts_once_and_marks_my_signature(petition, signers) -> None:
    _, client = signers[0]

    signed = sign(client, petition["id"])

    assert signed["id"] == petition["id"]
    assert signed["signature_count"] == 1
    assert signed["my_signature"] is True


def test_each_signer_adds_one(petition, signers) -> None:
    for i, (_, client) in enumerate(signers, start=1):
        assert sign(client, petition["id"])["signature_count"] == i


def test_second_signature_is_refused_and_does_not_count(petition, signers) -> None:
    """FR-14, UC-05 E2."""
    _, client = signers[0]
    sign(client, petition["id"])

    response = client.put(f"{API}/{petition['id']}/signature")

    assert response.status_code == 409, response.text
    assert error_code(response) == "PETITION_ALREADY_SIGNED"
    assert detail(client, petition["id"])["signature_count"] == 1


def test_withdrawing_removes_one(petition, signers) -> None:
    """UC-05 A2."""
    (_, first), (_, second) = signers[0], signers[1]
    sign(first, petition["id"])
    sign(second, petition["id"])

    withdraw(first, petition["id"])

    mine = detail(first, petition["id"])
    assert mine["signature_count"] == 1
    assert mine["my_signature"] is False


def test_withdrawing_without_a_signature_changes_nothing(petition, signers) -> None:
    """#17 karar 2: 204, sayı aynı."""
    (_, first), (_, second) = signers[0], signers[1]
    sign(first, petition["id"])

    withdraw(second, petition["id"])
    withdraw(second, petition["id"])

    assert detail(second, petition["id"])["signature_count"] == 1


def test_can_sign_again_after_withdrawing(petition, signers) -> None:
    _, client = signers[0]
    sign(client, petition["id"])
    withdraw(client, petition["id"])

    assert sign(client, petition["id"])["signature_count"] == 1


def test_creator_can_sign_their_own_petition(petition, as_creator) -> None:
    assert sign(as_creator, petition["id"])["signature_count"] == 1


def test_catalog_petitions_are_signed_the_same_way(as_creator, courses, signers) -> None:
    petition = create(as_creator, catalog(courses["MAT 103E"], "new_section"))

    assert sign(signers[0][1], petition["id"])["signature_count"] == 1


@pytest.mark.parametrize("method", ["put", "delete"])
def test_signing_an_unknown_petition_is_404(as_creator, method: str) -> None:
    response = as_creator.request(method, f"{API}/999999/signature")

    assert response.status_code == 404, response.text
    assert error_code(response) == "PETITION_NOT_FOUND"
