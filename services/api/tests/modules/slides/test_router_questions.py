"""Soru ucu (#21): FR-23, FR-27, ADR-0005 §3, NFR-09, NFR-12.

Saklanan cevaplar (#41) `test_question_cache.py` ve `test_question_cache_race.py`'de sınanır.
"""

import logging

import pytest
from sqlalchemy import select

from app.core.llm import LLMUnavailableError
from app.modules.slides.models import DocumentQA

API = "/api/v1/slides"


def _code(response) -> str:
    return response.json()["error"]["code"]


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf) -> dict:
    pdf = make_pdf("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
    response = upload(as_moderator, course_id, pdf)
    assert response.status_code == 201, response.text
    return response.json()


def _ask(client, document_id: int, question: str):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def test_member_gets_answer_with_document_id_and_page_refs(db, as_member, document, fake_llm):
    fake_llm.reply = "TCP üç yollu el sıkışma kullanır [Slayt #2]."

    response = _ask(as_member, document["id"], "TCP el sıkışması nasıl yapılır")

    assert response.status_code == 200, response.text
    assert response.json() == {
        "document_id": document["id"],
        "document_version": 1,
        "answer_text": "TCP üç yollu el sıkışma kullanır [Slayt #2].",
        "page_refs": [2],
        "citations": [{"slide_number": 2, "quote": "TCP üç yollu el sıkışması kullanır"}],
        "is_not_covered": False,
        "qa_id": db.scalars(select(DocumentQA.qa_id)).one(),
        "answer_version": 1,
    }
    assert fake_llm.calls == 1


def test_question_below_threshold_is_not_covered_without_llm(as_member, document, fake_llm):
    response = _ask(as_member, document["id"], "Fotosentez hangi organelde olur")

    assert response.status_code == 200
    assert response.json()["is_not_covered"] is True
    assert response.json()["page_refs"] == []
    assert (
        response.json()["answer_text"] == "Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı."
    )
    assert fake_llm.calls == 0


def test_admin_and_moderator_can_ask(as_admin, as_moderator, document) -> None:
    assert _ask(as_admin, document["id"], "TCP el sıkışması").status_code == 200
    assert _ask(as_moderator, document["id"], "TCP el sıkışması").status_code == 200


def test_ask_requires_login(anonymous, document) -> None:
    response = _ask(anonymous, document["id"], "TCP")

    assert response.status_code == 401
    assert _code(response) == "UNAUTHORIZED"


def test_non_member_cannot_ask(as_outsider, document, fake_llm) -> None:
    response = _ask(as_outsider, document["id"], "TCP el sıkışması")

    assert response.status_code == 403
    assert _code(response) == "NOT_COMMUNITY_MEMBER"
    assert fake_llm.calls == 0


def test_ask_unknown_document_is_404(as_member) -> None:
    response = _ask(as_member, 999_999, "TCP")

    assert response.status_code == 404
    assert _code(response) == "DOCUMENT_NOT_FOUND"


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
def test_invalid_question_is_validation_error(as_member, document, question) -> None:
    response = _ask(as_member, document["id"], question)

    assert response.status_code == 422
    assert _code(response) == "VALIDATION_ERROR"


# --- FR-23: yalnızca açılan dokümanın güncel sürümü -----------------------------------------------
def test_answer_never_comes_from_old_version(
    as_member, as_moderator, document, course_id, make_pdf, store, embedder, fake_llm
) -> None:
    replaced = as_moderator.put(
        f"{API}/documents/{document['id']}/file",
        data={"share_consent": "true"},
        files={"file": ("v2.pdf", make_pdf("QUIC protokolü HTTP/3 için"), "application/pdf")},
    )
    assert replaced.json()["document_version"] == 2

    # Silinemeyen eski sürüm parçası kalsa bile sorguya girmez.
    from app.modules.slides.chunking import chunk_pages

    leftover = chunk_pages(
        [(2, "TCP üç yollu el sıkışması kullanır")],
        course_id=course_id,
        deck_id=document["id"],
        document_id=document["id"],
        document_version=1,
    )
    store.upsert(course_id, leftover, embedder.embed([c.text for c in leftover]))

    old_topic = _ask(as_member, document["id"], "TCP el sıkışması nasıl yapılır")
    fake_llm.reply = "QUIC, HTTP/3'ün taşıma protokolüdür [Slayt #1]."
    new_topic = _ask(as_member, document["id"], "QUIC protokolü nedir")

    assert old_topic.json()["is_not_covered"] is True
    assert old_topic.json()["document_version"] == 2
    assert new_topic.json()["page_refs"] == [1]
    assert new_topic.json()["document_version"] == 2


def test_answer_never_uses_another_document(
    as_member, as_moderator, document, course_id, upload, make_pdf, fake_llm
) -> None:
    other = upload(as_moderator, course_id, make_pdf("Fotosentez kloroplastta olur")).json()

    response = _ask(as_member, document["id"], "Fotosentez kloroplastta mı olur")

    assert response.json()["is_not_covered"] is True
    assert (
        _ask(as_member, other["id"], "Fotosentez kloroplastta mı olur").json()["is_not_covered"]
        is False
    )


# --- NFR-09: AI servisi yokken ------------------------------------------------------------------
def test_llm_down_returns_503_envelope_and_other_endpoints_work(
    as_member, as_moderator, document, course_id, upload, make_pdf, fake_llm
) -> None:
    fake_llm.fail = True

    response = _ask(as_member, document["id"], "TCP el sıkışması nasıl yapılır")

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "LLM_UNAVAILABLE",
            "message": LLMUnavailableError.default_message,
            "details": {},
        }
    }
    assert as_member.get(f"{API}/courses/{course_id}/documents").status_code == 200
    assert upload(as_moderator, course_id, make_pdf("Yeni hafta")).status_code == 201
    not_covered = _ask(as_member, document["id"], "Fotosentez hangi organelde olur")
    assert not_covered.status_code == 200  # LLM gerektirmeyen cevap çalışır


def test_retrieval_failure_is_503_index_unavailable(as_member, document, store, monkeypatch):
    def broken_query(*args, **kwargs):
        raise RuntimeError("chroma kapalı")

    monkeypatch.setattr(store, "query", broken_query)

    response = _ask(as_member, document["id"], "TCP")

    assert response.status_code == 503
    assert _code(response) == "SLIDES_INDEX_UNAVAILABLE"


# --- NFR-12: kullanım kaydı ---------------------------------------------------------------------
def test_llm_usage_is_logged_without_question_text(as_member, document, caplog) -> None:
    caplog.set_level(logging.INFO, logger="app.modules.slides")

    _ask(as_member, document["id"], "TCP el sıkışması nasıl yapılır")

    usage = [r.getMessage() for r in caplog.records if "AI kullanımı" in r.getMessage()]
    assert usage == [
        f"AI kullanımı: module=slides operation=answer document_id={document['id']} "
        "document_version=1 provider=fake model=fake-1 input_tokens=12 output_tokens=7"
    ]
    assert "el sıkışması nasıl" not in caplog.text


def test_not_covered_answer_logs_no_usage(as_member, document, caplog) -> None:
    caplog.set_level(logging.INFO, logger="app.modules.slides")

    _ask(as_member, document["id"], "Fotosentez hangi organelde olur")

    assert "AI kullanımı" not in caplog.text
