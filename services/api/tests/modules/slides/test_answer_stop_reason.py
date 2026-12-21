"""#247 (karar A): yarım ya da reddedilmiş AI cevabı gösterilmez ve saklanmaz.

`stop_reason` `END` değilse kullanım kaydı yine yazılır (çağrı yapıldı ve ödendi, NFR-12), cevap
önbelleğe (qcache) ve soru vektörü depoya yazılmaz. Reddedilen ya da bilinmeyen sebeple biten
cevap 503 `LLM_UNAVAILABLE`, token sınırına takılan cevap 422 `ANSWER_TOO_LONG` alır (#358).
Öğrenci tekrar sorabilir; o zaman AI yeniden çağrılır.
"""

import logging

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.llm import StopReason
from app.modules.ai_usage.models import AIUsageRecord
from app.modules.slides.models import DocumentQA
from app.modules.slides.normalize import normalize_question

API = "/api/v1/slides"
QUESTION = "TCP el sıkışması nasıl yapılır?"
ANSWER = "TCP üç yollu el sıkışma kullanır [Slayt #2]."
NOT_END = [StopReason.MAX_TOKENS, StopReason.REFUSAL, StopReason.OTHER]
# #358: MAX_TOKENS artık 422 ANSWER_TOO_LONG; 503 bekleyen testler yalnızca bu ikisiyle.
UNAVAILABLE = [StopReason.REFUSAL, StopReason.OTHER]
TOO_LONG = "Cevap çok uzun olduğu için tamamlanamadı. Sorunuzu daraltın."


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm) -> dict:
    pdf = make_pdf("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
    response = upload(as_moderator, course_id, pdf)
    assert response.status_code == 201, response.text
    fake_llm.reply = ANSWER
    return response.json()


def _ask(client, document_id: int, question: str = QUESTION):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def _usage(db: Session) -> list[AIUsageRecord]:
    db.expire_all()
    return list(db.scalars(select(AIUsageRecord).order_by(AIUsageRecord.id)))


def _stored_answers(db: Session, document_id: int) -> int:
    db.expire_all()
    return db.scalar(
        select(func.count()).select_from(DocumentQA).where(DocumentQA.document_id == document_id)
    )


def _question_vectors(store, course_id: int) -> dict:
    return store.question_vectors()._items.get(course_id, {})


@pytest.mark.parametrize("reason", UNAVAILABLE)
def test_unfinished_answer_returns_503(as_member, document, fake_llm, reason) -> None:
    fake_llm.stop_reason = reason

    response = _ask(as_member, document["id"])

    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "LLM_UNAVAILABLE"
    assert fake_llm.calls == 1


def test_answer_cut_at_max_tokens_returns_answer_too_long(as_member, document, fake_llm) -> None:
    fake_llm.stop_reason = StopReason.MAX_TOKENS

    response = _ask(as_member, document["id"])

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "ANSWER_TOO_LONG"
    assert response.json()["error"]["message"] == TOO_LONG
    assert fake_llm.calls == 1


@pytest.mark.parametrize("reason", NOT_END)
def test_unfinished_answer_keeps_the_usage_row(db, as_member, document, fake_llm, reason) -> None:
    fake_llm.stop_reason = reason

    _ask(as_member, document["id"])

    (row,) = _usage(db)  # çağrı yapıldı ve ödendi (NFR-12)
    assert (row.module, row.operation) == ("slides", "answer")
    assert (row.input_tokens, row.output_tokens) == (12, 7)
    assert (row.subject_type, row.subject_id) == ("document", document["id"])


@pytest.mark.parametrize("reason", NOT_END)
def test_unfinished_answer_is_not_cached(
    db, as_member, document, fake_llm, store, course_id, reason
) -> None:
    fake_llm.stop_reason = reason

    _ask(as_member, document["id"])

    assert _stored_answers(db, document["id"]) == 0
    assert _question_vectors(store, course_id) == {}


@pytest.mark.parametrize("reason", UNAVAILABLE)
def test_question_with_only_punctuation_is_also_refused(
    db, as_member, document, embedder, fake_llm, monkeypatch, reason
) -> None:
    """Önbelleğe bakılmayan yol da yarım cevabı göstermez.

    Sahte embedder "?" için sıfır vektör üretir; AI'a gidilsin diye noktalama metni kapsanan
    sorunun vektörüne çevrilir (`test_question_cache.py` ile aynı yol).
    """
    real_embed = embedder.embed
    monkeypatch.setattr(
        embedder,
        "embed",
        lambda texts: real_embed([t if normalize_question(t) else QUESTION for t in texts]),
    )
    fake_llm.stop_reason = reason

    response = _ask(as_member, document["id"], "?")

    assert response.status_code == 503, response.text
    assert fake_llm.calls == 1
    assert len(_usage(db)) == 1


def test_question_with_only_punctuation_cut_at_max_tokens_is_answer_too_long(
    db, as_member, document, embedder, fake_llm, monkeypatch
) -> None:
    real_embed = embedder.embed
    monkeypatch.setattr(
        embedder,
        "embed",
        lambda texts: real_embed([t if normalize_question(t) else QUESTION for t in texts]),
    )
    fake_llm.stop_reason = StopReason.MAX_TOKENS

    response = _ask(as_member, document["id"], "?")

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "ANSWER_TOO_LONG"
    assert fake_llm.calls == 1
    assert len(_usage(db)) == 1


@pytest.mark.parametrize("reason", UNAVAILABLE)
def test_asking_again_calls_the_ai_again(db, as_member, document, fake_llm, reason) -> None:
    fake_llm.stop_reason = reason
    assert _ask(as_member, document["id"]).status_code == 503

    fake_llm.stop_reason = StopReason.END
    response = _ask(as_member, document["id"])

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 2
    assert len(_usage(db)) == 2
    assert _stored_answers(db, document["id"]) == 1


def test_asking_again_after_answer_too_long_calls_the_ai_again(
    db, as_member, document, fake_llm
) -> None:
    fake_llm.stop_reason = StopReason.MAX_TOKENS
    first = _ask(as_member, document["id"])
    assert first.status_code == 422, first.text
    assert first.json()["error"]["code"] == "ANSWER_TOO_LONG"

    fake_llm.stop_reason = StopReason.END
    response = _ask(as_member, document["id"])

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 2
    assert len(_usage(db)) == 2
    assert _stored_answers(db, document["id"]) == 1


@pytest.mark.parametrize("reason", NOT_END)
def test_warning_has_the_reason_but_no_text(
    as_member, document, fake_llm, reason, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="app")
    fake_llm.stop_reason = reason
    fake_llm.reply = "GIZLI-YANIT [Slayt #2]."

    _ask(as_member, document["id"], "GIZLI-SORU TCP el sıkışması?")

    warnings = [
        r.getMessage()
        for r in caplog.records
        if r.levelno == logging.WARNING and str(reason) in r.getMessage()
    ]
    assert len(warnings) == 1, caplog.text
    assert f"document_id={document['id']}" in warnings[0]
    assert "GIZLI" not in caplog.text


def test_finished_answer_is_shown_cached_and_recorded(
    db, as_member, document, fake_llm, store, course_id
) -> None:
    response = _ask(as_member, document["id"])

    assert response.status_code == 200, response.text
    assert response.json()["answer_text"] == ANSWER
    assert response.json()["page_refs"] == [2]
    assert len(_usage(db)) == 1
    assert _stored_answers(db, document["id"]) == 1
    assert len(_question_vectors(store, course_id)) == 1


def test_unfinished_not_covered_reply_is_also_refused(db, as_member, document, fake_llm) -> None:
    # Kural basit: END dışı her sonuç 503; metin "slaytlarda yok" olsa da saklanmaz.
    fake_llm.reply = "Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı."
    fake_llm.stop_reason = StopReason.REFUSAL

    response = _ask(as_member, document["id"])

    assert response.status_code == 503, response.text
    assert len(_usage(db)) == 1
    assert _stored_answers(db, document["id"]) == 0


def test_question_endpoint_passes_the_answer_limit(as_member, document, fake_llm) -> None:
    assert _ask(as_member, document["id"]).status_code == 200

    assert fake_llm.max_tokens == [4096]
