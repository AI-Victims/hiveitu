"""Slayt asistanının AI kullanım kaydı (#124, NFR-12; ADR-0006 §4–5).

LLM gerçekten çağrıldığında tek bir `ai_usage` satırı yazılır; saklanan cevap döndüğünde ya da
slaytlarda cevap yoksa yazılmaz. Benzer isabet `test_question_cache_similar.py`'de.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ai_usage.models import AIUsageRecord
from app.modules.slides import qcache

API = "/api/v1/slides"
QUESTION = "TCP el sıkışması nasıl yapılır?"
NOT_COVERED_QUESTION = "Fotosentez hangi organelde olur"


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm) -> dict:
    pdf = make_pdf("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
    response = upload(as_moderator, course_id, pdf)
    assert response.status_code == 201, response.text
    fake_llm.reply = "TCP üç yollu el sıkışma kullanır [Slayt #2]."
    return response.json()


def _ask(client, document_id: int, question: str):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def _usage(db: Session) -> list[AIUsageRecord]:
    db.expire_all()
    return list(db.scalars(select(AIUsageRecord).order_by(AIUsageRecord.id)))


def test_answer_from_the_llm_writes_one_usage_row(db, as_member, document, fake_llm) -> None:
    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 1
    (row,) = _usage(db)
    assert row.module == "slides"
    assert row.operation == "answer"
    assert (row.provider, row.model) == ("fake", "fake-1")
    assert (row.input_tokens, row.output_tokens) == (12, 7)
    assert (row.subject_type, row.subject_id) == ("document", document["id"])


def test_each_llm_answer_writes_its_own_row(db, as_member, document, fake_llm) -> None:
    _ask(as_member, document["id"], QUESTION)
    _ask(as_member, document["id"], "UDP neden bağlantısızdır?")

    assert fake_llm.calls == 2
    assert len(_usage(db)) == 2


def test_stored_answer_writes_no_usage_row(db, as_member, document, fake_llm) -> None:
    _ask(as_member, document["id"], QUESTION)

    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 1
    assert len(_usage(db)) == 1


def test_not_covered_without_llm_writes_no_usage_row(db, as_member, document, fake_llm) -> None:
    response = _ask(as_member, document["id"], NOT_COVERED_QUESTION)

    assert response.status_code == 200, response.text
    assert response.json()["is_not_covered"] is True
    assert fake_llm.calls == 0
    assert _usage(db) == []


def test_llm_down_writes_no_usage_row(db, as_member, document, fake_llm) -> None:
    fake_llm.fail = True

    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 503
    assert _usage(db) == []


def test_usage_row_stays_when_the_answer_cannot_be_stored(
    db, as_member, document, fake_llm, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Cevap üretilirken doküman kaldırıldı: `store_answer` None döner, istek 404 olur. AI isteği
    # yapılmış ve harcanmıştır; kayıt geri alınmaz.
    monkeypatch.setattr(qcache, "store_answer", lambda *args, **kwargs: None)

    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 404
    assert fake_llm.calls == 1
    (row,) = _usage(db)
    assert (row.subject_type, row.subject_id) == ("document", document["id"])
