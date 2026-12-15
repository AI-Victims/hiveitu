"""Aynı anda AI'ı bekleyen slayt sorularının sınırı (#210, NFR-09)."""

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.ai_usage.models import AIUsageRecord
from app.modules.slides import service
from app.modules.slides.models import DocumentQA

API = "/api/v1/slides"
QUESTION = "TCP el sıkışması nasıl yapılır?"
NOT_COVERED_QUESTION = "Fotosentez hangi organelde olur"


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf) -> dict:
    response = upload(as_moderator, course_id, make_pdf("TCP üç yollu el sıkışması kullanır"))
    assert response.status_code == 201, response.text
    return response.json()


def _ask(client, document: dict, question: str = QUESTION):
    return client.post(f"{API}/documents/{document['id']}/questions", json={"question": question})


def _assert_unavailable(response) -> None:
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "LLM_UNAVAILABLE"


def _count(db: Session, model: type) -> int:
    return db.scalar(select(func.count()).select_from(model))


@contextmanager
def _full_slots() -> Iterator[None]:
    """Blok boyunca bütün yerler dolu."""
    with ExitStack() as held:
        for _ in range(service.MAX_CONCURRENT_ANSWERS):
            assert held.enter_context(service._answer_slots.try_slot())
        yield


def test_limit_is_eight() -> None:
    assert service.MAX_CONCURRENT_ANSWERS == service._answer_slots.size == 8


def test_no_free_slot_returns_503_without_asking_the_ai(db, as_member, document, fake_llm) -> None:
    with _full_slots():
        _assert_unavailable(_ask(as_member, document))

    assert fake_llm.calls == 0
    assert (_count(db, DocumentQA), _count(db, AIUsageRecord)) == (0, 0)
    assert _ask(as_member, document).status_code == 200


def test_stored_answer_needs_no_slot(as_member, document, fake_llm) -> None:
    first = _ask(as_member, document)
    assert first.status_code == 200, first.text

    with _full_slots():
        second = _ask(as_member, document)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert fake_llm.calls == 1


def test_question_below_threshold_needs_no_slot(as_member, document, fake_llm) -> None:
    with _full_slots():
        response = _ask(as_member, document, NOT_COVERED_QUESTION)

    assert response.status_code == 200, response.text
    assert response.json()["is_not_covered"] is True
    assert fake_llm.calls == 0


def test_slot_is_held_only_while_the_ai_is_asked(
    as_member, document, fake_llm, monkeypatch
) -> None:
    in_use: list[int] = []
    complete = fake_llm.complete

    def spy(prompt: str, *, system: str | None = None, max_tokens: int | None = None):
        in_use.append(service._answer_slots.in_use)
        return complete(prompt, system=system, max_tokens=max_tokens)

    monkeypatch.setattr(fake_llm, "complete", spy)

    assert _ask(as_member, document).status_code == 200

    assert in_use == [1]
    assert service._answer_slots.in_use == 0


def test_slot_is_given_back_after_an_error(as_member, document, fake_llm) -> None:
    fake_llm.fail = True
    for _ in range(service.MAX_CONCURRENT_ANSWERS + 1):
        _assert_unavailable(_ask(as_member, document))
    assert fake_llm.calls == service.MAX_CONCURRENT_ANSWERS + 1

    fake_llm.fail = False
    assert _ask(as_member, document).status_code == 200
