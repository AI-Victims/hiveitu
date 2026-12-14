"""#42: dokümanda paylaşılan sorular (FR-25–FR-27, ADR-0006 §5)."""

import pytest

from app.modules.slides.qcache import remove_answer

API = "/api/v1/slides"
Q1 = "TCP el sıkışması nasıl yapılır?"
Q2 = "UDP bağlantısız mı çalışır?"
Q3 = "Fotosentez hangi organelde olur"


def _code(response) -> str:
    return response.json()["error"]["code"]


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm) -> dict:
    pdf = make_pdf("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
    response = upload(as_moderator, course_id, pdf)
    assert response.status_code == 201, response.text
    fake_llm.reply = "TCP üç yollu el sıkışma kullanır [Slayt #2]."
    return response.json()


def _ask(client, document_id: int, question: str):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def _list(client, document_id: int, **params):
    return client.get(f"{API}/documents/{document_id}/questions", params=params)


def test_member_lists_questions_most_asked_first(as_member, document, fake_llm) -> None:
    assert _ask(as_member, document["id"], Q1).status_code == 200
    first_q2 = _ask(as_member, document["id"], Q2)
    assert first_q2.status_code == 200
    assert _ask(as_member, document["id"], Q2).status_code == 200
    assert fake_llm.calls == 2  # Q2 ikinci kez önbellekten

    response = _list(as_member, document["id"])

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [item["question_text"] for item in items] == [Q2, Q1]
    assert [item["ask_count"] for item in items] == [2, 1]
    assert all(item["document_id"] == document["id"] for item in items)
    assert all(item["document_version"] == 1 for item in items)
    assert all(item["is_stale"] is False for item in items)
    assert all(item["is_removed"] is False for item in items)
    assert all(item["can_report"] is True for item in items)
    assert all(item["answer_text"] for item in items)


def test_list_needs_membership(anonymous, as_outsider, as_member, document) -> None:
    assert _list(anonymous, document["id"]).status_code == 401
    outsider = _list(as_outsider, document["id"])
    assert outsider.status_code == 403
    assert _code(outsider) == "NOT_COMMUNITY_MEMBER"
    assert _list(as_member, 999_999).status_code == 404


def test_earlier_version_questions_are_listed_after_current_ones(
    as_member, as_moderator, document, course_id, make_pdf, fake_llm
) -> None:
    assert _ask(as_member, document["id"], Q1).status_code == 200
    # Eski sürüm sorusunu iki kez sor: ask_count yüksek olsa da güncelin önüne geçmemeli.
    assert _ask(as_member, document["id"], Q1).status_code == 200

    replaced = as_moderator.put(
        f"{API}/documents/{document['id']}/file",
        data={"share_consent": "true"},
        files={
            "file": ("v2.pdf", make_pdf("Yeni", "QUIC HTTP/3 için kullanılır"), "application/pdf")
        },
    )
    assert replaced.status_code == 200, replaced.text
    assert replaced.json()["document_version"] == 2
    fake_llm.reply = "QUIC HTTP/3 için kullanılır [Slayt #2]."
    assert _ask(as_member, document["id"], Q3).status_code == 200

    response = _list(as_member, document["id"])

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [item["is_stale"] for item in items] == [False, True]
    assert [item["document_version"] for item in items] == [2, 1]
    assert items[0]["question_text"] == Q3
    assert items[1]["question_text"] == Q1
    assert items[1]["ask_count"] == 2


def test_removed_answer_is_a_placeholder_and_cannot_be_reported(db, as_member, document) -> None:
    asked = _ask(as_member, document["id"], Q1)
    assert asked.status_code == 200, asked.text
    qa_id = asked.json()["qa_id"]
    assert remove_answer(db, qa_id=qa_id, answer_version=1) is not None
    db.commit()

    response = _list(as_member, document["id"])

    assert response.status_code == 200, response.text
    (item,) = response.json()["items"]
    assert item["qa_id"] == qa_id
    assert item["is_removed"] is True
    assert item["answer_text"] is None
    assert item["page_refs"] == []
    assert item["can_report"] is False
    assert item["question_text"] == Q1


def test_cursor_paginates_without_duplicates(as_member, document) -> None:
    for question in (Q1, Q2, Q3):
        assert _ask(as_member, document["id"], question).status_code == 200

    seen: list[int] = []
    cursor = None
    while True:
        params = {"limit": 1}
        if cursor:
            params["cursor"] = cursor
        response = _list(as_member, document["id"], **params)
        assert response.status_code == 200, response.text
        body = response.json()
        seen.extend(item["qa_id"] for item in body["items"])
        cursor = body["next_cursor"]
        if cursor is None:
            break

    assert len(seen) == len(set(seen)) == 3


def test_invalid_cursor_is_a_validation_error(as_member, document) -> None:
    response = _list(as_member, document["id"], cursor="not-a-cursor")

    assert response.status_code == 400
    assert _code(response) == "INVALID_CURSOR"
