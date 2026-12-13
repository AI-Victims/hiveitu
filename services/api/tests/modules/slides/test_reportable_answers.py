"""#34: moderasyonun kullandığı `slides.public.get_reportable_answers` (ADR-0013 §5.4, §5.5)."""

import pytest
from sqlalchemy import select

from app.modules.slides.models import DocumentQA
from app.modules.slides.public import ReportableAnswer, get_reportable_answers, remove_answer

API = "/api/v1/slides"
QUESTION = "TCP el sıkışması nasıl yapılır?"


@pytest.fixture
def document_id(as_moderator, course_id, upload, make_pdf) -> int:
    response = upload(as_moderator, course_id, make_pdf("Giriş", "TCP üç yollu el sıkışması"))
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def qa_id(db, as_member, document_id, fake_llm) -> int:
    fake_llm.reply = "Üç adımda [Slayt #2]."
    response = as_member.post(
        f"{API}/documents/{document_id}/questions", json={"question": QUESTION}
    )
    assert response.status_code == 200, response.text
    return db.scalars(select(DocumentQA.qa_id)).one()


def test_reportable_answer_has_the_community_of_the_course(db, qa_id, community_id) -> None:
    assert get_reportable_answers(db, [qa_id, 999_999]) == {
        qa_id: ReportableAnswer(
            qa_id=qa_id,
            answer_version=1,
            community_id=community_id,
            question_text=QUESTION,
            answer_text="Üç adımda [Slayt #2].",
            is_removed=False,
        )
    }


def test_reportable_answer_follows_removal_and_regeneration(
    db, as_member, document_id, qa_id, fake_llm
) -> None:
    remove_answer(db, qa_id=qa_id, answer_version=1)
    db.commit()
    assert get_reportable_answers(db, [qa_id])[qa_id].is_removed is True

    fake_llm.reply = "Yeni cevap [Slayt #2]."
    as_member.post(f"{API}/documents/{document_id}/questions", json={"question": QUESTION})

    answer = get_reportable_answers(db, [qa_id])[qa_id]
    assert (answer.answer_version, answer.answer_text, answer.is_removed) == (
        2,
        "Yeni cevap [Slayt #2].",
        False,
    )


def test_answers_of_a_removed_document_are_gone(db, as_moderator, document_id, qa_id) -> None:
    response = as_moderator.delete(f"{API}/documents/{document_id}")
    assert response.status_code == 204, response.text

    assert get_reportable_answers(db, [qa_id]) == {}


def test_no_ids_give_no_answers(db) -> None:
    assert get_reportable_answers(db, []) == {}
