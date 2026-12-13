"""Soru önbelleği, exact eşleşme (#41, FR-24–FR-26, NFR-09; ADR-0006 §2–§6).

Uç testleri: sahte embedder, bellek içi depo ve çağrıları sayan `FakeLLM` (conftest). Satırlar
aynı test oturumundan okunur (`_rows`). Eşzamanlılık testleri `test_question_cache_race.py`'de.
"""

import logging

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.slides.models import DocumentQA
from app.modules.slides.normalize import normalize_question, question_hash
from app.modules.slides.public import RemovedAnswer, remove_answer
from app.modules.slides.qcache import find_exact

API = "/api/v1/slides"
QUESTION = "TCP el sıkışması nasıl yapılır?"
SAME_QUESTION_OTHER_WORDING = "  tcp EL SIKIŞMASI   nasıl yapılır "
NOT_COVERED_QUESTION = "Fotosentez hangi organelde olur"
NOT_COVERED_TEXT = "Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı."
FIRST_REPLY = "TCP üç yollu el sıkışma kullanır [Slayt #2]."


def _code(response) -> str:
    return response.json()["error"]["code"]


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm) -> dict:
    pdf = make_pdf("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
    response = upload(as_moderator, course_id, pdf)
    assert response.status_code == 201, response.text
    fake_llm.reply = FIRST_REPLY
    return response.json()


def _ask(client, document_id: int, question: str):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def _rows(db: Session, document_id: int) -> list[DocumentQA]:
    db.expire_all()
    return list(
        db.scalars(
            select(DocumentQA)
            .where(DocumentQA.document_id == document_id)
            .order_by(DocumentQA.qa_id)
        )
    )


def _broken(*args, **kwargs):
    raise RuntimeError("vektör deposu kapalı")


# --- FR-24: tekrar sorulan soru saklanan cevaptan döner -----------------------------------------
def test_first_answer_is_stored_with_its_key(db, as_member, document) -> None:
    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 200, response.text
    (row,) = _rows(db, document["id"])
    assert row.document_version == 1
    assert row.question_text == QUESTION
    assert row.question_norm == normalize_question(QUESTION)
    assert row.question_hash == question_hash(normalize_question(QUESTION))
    assert row.answer_text == response.json()["answer_text"] == FIRST_REPLY
    assert row.page_refs == [2]
    assert row.is_not_covered is False
    assert row.answer_version == 1
    assert row.ask_count == 1
    assert row.is_stale is False
    assert row.is_removed is False
    assert row.created_at is not None
    assert row.last_asked_at is not None


def test_repeated_question_returns_stored_answer_without_llm(
    db, as_member, document, fake_llm, caplog
) -> None:
    caplog.set_level(logging.INFO, logger="app.modules.slides")
    first = _ask(as_member, document["id"], QUESTION)
    fake_llm.reply = "Bu cevap üretilmemeli [Slayt #2]."

    second = _ask(as_member, document["id"], QUESTION)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert fake_llm.calls == 1
    (row,) = _rows(db, document["id"])
    assert row.ask_count == 2  # FR-25
    usage = [r for r in caplog.records if "AI kullanımı" in r.getMessage()]
    assert len(usage) == 1  # yalnızca ilk (miss) istek
    hits = [r.getMessage() for r in caplog.records if r.getMessage().startswith("qcache hit")]
    assert hits == [f"qcache hit kind=exact qa_id={row.qa_id}"]
    assert "el sıkışması" not in caplog.text


def test_normalized_wording_hits_the_same_row(db, as_member, document, fake_llm) -> None:
    first = _ask(as_member, document["id"], QUESTION)

    second = _ask(as_member, document["id"], SAME_QUESTION_OTHER_WORDING)

    assert second.json() == first.json()
    assert fake_llm.calls == 1
    (row,) = _rows(db, document["id"])
    assert row.ask_count == 2
    assert row.question_text == QUESTION  # ilk soran ifade saklanır


def test_different_question_is_a_miss(db, as_member, document, fake_llm) -> None:
    _ask(as_member, document["id"], QUESTION)

    _ask(as_member, document["id"], "UDP bağlantısız mı çalışır")

    assert fake_llm.calls == 2
    assert len(_rows(db, document["id"])) == 2


def test_punctuation_only_questions_skip_the_cache(
    db, as_member, document, embedder, fake_llm, monkeypatch, caplog
) -> None:
    """Normalize hâli boş sorular aynı hash'e iner; önbelleğe alınmaz (#147 incelemesi, madde 2).

    Sahte embedder "?" için sıfır vektör üretir ve getirme kapsam dışı çıkar. LLM'e gidildiğini
    görmek için yalnızca noktalamadan oluşan metin kapsanan sorunun vektörüne çevrilir.
    """
    caplog.set_level(logging.INFO, logger="app.modules.slides")
    real_embed = embedder.embed
    monkeypatch.setattr(
        embedder,
        "embed",
        lambda texts: real_embed([t if normalize_question(t) else QUESTION for t in texts]),
    )
    fake_llm.reply = "Birinci cevap [Slayt #2]."
    first = _ask(as_member, document["id"], "?")
    fake_llm.reply = "İkinci cevap [Slayt #2]."

    second = _ask(as_member, document["id"], "!!!")

    assert first.status_code == second.status_code == 200, (first.text, second.text)
    assert first.json()["answer_text"] == "Birinci cevap [Slayt #2]."
    assert second.json()["answer_text"] == "İkinci cevap [Slayt #2]."
    assert fake_llm.calls == 2
    assert _rows(db, document["id"]) == []
    assert not [r for r in caplog.records if r.getMessage().startswith("qcache hit")]


def test_hit_counts_every_asker(db, as_member, as_admin, as_moderator, document, fake_llm):
    for client in (as_member, as_admin, as_moderator):
        assert _ask(client, document["id"], QUESTION).status_code == 200

    assert fake_llm.calls == 1
    assert _rows(db, document["id"])[0].ask_count == 3


def test_answers_are_per_document(
    db, as_member, as_moderator, document, course_id, upload, make_pdf, fake_llm
) -> None:
    other = upload(as_moderator, course_id, make_pdf("TCP üç yollu el sıkışması kullanır"))
    _ask(as_member, document["id"], QUESTION)
    fake_llm.reply = "Diğer dokümanda TCP [Slayt #1]."

    response = _ask(as_member, other.json()["id"], QUESTION)

    assert fake_llm.calls == 2
    assert response.json()["answer_text"] == "Diğer dokümanda TCP [Slayt #1]."


# --- ADR-0005 §3: "not covered" cevabı da saklanır ve tekrar kullanılır -------------------------
def test_not_covered_answer_is_stored_and_reused(db, as_member, document, store, fake_llm):
    first = _ask(as_member, document["id"], NOT_COVERED_QUESTION)
    store.query = _broken  # isabet getirme yapmaz

    second = _ask(as_member, document["id"], NOT_COVERED_QUESTION)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert second.json()["is_not_covered"] is True
    assert fake_llm.calls == 0
    (row,) = _rows(db, document["id"])
    assert row.is_not_covered is True
    assert row.answer_text == NOT_COVERED_TEXT
    assert row.page_refs == []
    assert row.ask_count == 2


# --- NFR-09: AI servisi ya da vektör deposu yokken -----------------------------------------------
def test_llm_down_hit_still_answers(db, as_member, document, fake_llm) -> None:
    first = _ask(as_member, document["id"], QUESTION)
    fake_llm.fail = True

    second = _ask(as_member, document["id"], SAME_QUESTION_OTHER_WORDING)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert fake_llm.calls == 1
    assert _rows(db, document["id"])[0].ask_count == 2


def test_llm_down_miss_is_503_and_stores_nothing(db, as_member, document, fake_llm) -> None:
    fake_llm.fail = True

    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 503
    assert _code(response) == "LLM_UNAVAILABLE"
    assert _rows(db, document["id"]) == []


def test_llm_down_not_covered_miss_is_stored(db, as_member, document, fake_llm) -> None:
    fake_llm.fail = True

    response = _ask(as_member, document["id"], NOT_COVERED_QUESTION)

    assert response.status_code == 200
    (row,) = _rows(db, document["id"])
    assert row.is_not_covered is True


def test_vector_store_and_embedder_down_hit_still_answers(
    db, as_member, document, store, embedder, fake_llm
) -> None:
    first = _ask(as_member, document["id"], QUESTION)
    store.query = _broken
    embedder.embed = _broken

    second = _ask(as_member, document["id"], QUESTION)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert _rows(db, document["id"])[0].ask_count == 2


def test_vector_store_down_miss_is_503_and_stores_nothing(db, as_member, document, store):
    store.query = _broken

    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 503
    assert _code(response) == "SLIDES_INDEX_UNAVAILABLE"
    assert _rows(db, document["id"]) == []


# --- FR-24: moderatörün kaldırdığı cevap tekrar kullanılmaz --------------------------------------
def test_removed_answer_is_regenerated_in_the_same_row(db, as_member, document, fake_llm):
    _ask(as_member, document["id"], QUESTION)
    (row,) = _rows(db, document["id"])
    assert remove_answer(db, qa_id=row.qa_id, answer_version=1) is not None
    db.commit()
    fake_llm.reply = "TCP SYN, SYN-ACK ve ACK ile bağlanır [Slayt #2]."

    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 200, response.text
    assert response.json()["answer_text"] == "TCP SYN, SYN-ACK ve ACK ile bağlanır [Slayt #2]."
    assert fake_llm.calls == 2
    (regenerated,) = _rows(db, document["id"])
    assert regenerated.qa_id == row.qa_id
    assert regenerated.answer_version == 2
    assert regenerated.is_removed is False
    assert regenerated.ask_count == 2  # korunur ve bu soru için artar
    assert regenerated.answer_text == response.json()["answer_text"]

    # Yeniden üretilen cevap artık isabet eder.
    assert _ask(as_member, document["id"], QUESTION).json() == response.json()
    assert fake_llm.calls == 2


def test_remove_answer_returns_a_copy_for_the_moderation_record(
    db, as_member, document, course_id
) -> None:
    _ask(as_member, document["id"], QUESTION)
    (row,) = _rows(db, document["id"])

    removed = remove_answer(db, qa_id=row.qa_id, answer_version=1)

    assert removed == RemovedAnswer(
        qa_id=row.qa_id,
        answer_version=1,
        document_id=document["id"],
        course_id=course_id,
        question_text=QUESTION,
        answer_text=FIRST_REPLY,
        page_refs=[2],
        is_not_covered=False,
    )


def test_remove_answer_does_not_commit(db, as_member, document) -> None:
    _ask(as_member, document["id"], QUESTION)
    (row,) = _rows(db, document["id"])

    remove_answer(db, qa_id=row.qa_id, answer_version=1)
    db.rollback()

    assert _rows(db, document["id"])[0].is_removed is False


def test_remove_answer_with_old_version_is_a_no_op(db, as_member, document, fake_llm) -> None:
    _ask(as_member, document["id"], QUESTION)
    qa_id = _rows(db, document["id"])[0].qa_id
    remove_answer(db, qa_id=qa_id, answer_version=1)
    db.commit()
    fake_llm.reply = "Yeni cevap [Slayt #2]."
    _ask(as_member, document["id"], QUESTION)  # answer_version 2

    assert remove_answer(db, qa_id=qa_id, answer_version=1) is None
    db.commit()

    (row,) = _rows(db, document["id"])
    assert row.is_removed is False
    assert row.answer_version == 2
    assert row.answer_text == "Yeni cevap [Slayt #2]."


def test_remove_answer_twice_or_unknown_returns_none(db, as_member, document) -> None:
    _ask(as_member, document["id"], QUESTION)
    qa_id = _rows(db, document["id"])[0].qa_id

    assert remove_answer(db, qa_id=qa_id, answer_version=1) is not None
    assert remove_answer(db, qa_id=qa_id, answer_version=1) is None
    assert remove_answer(db, qa_id=qa_id, answer_version=2) is None
    assert remove_answer(db, qa_id=999_999_999, answer_version=1) is None


# --- Bildirme kimliği (#34): yanıttaki (`qa_id`, `answer_version`) -------------------------------
def test_answer_identity_is_the_stored_row_on_miss_hit_and_regeneration(
    db, as_member, document
) -> None:
    def identity() -> tuple[int, int]:
        body = _ask(as_member, document["id"], QUESTION).json()
        return body["qa_id"], body["answer_version"]

    first = identity()
    (row,) = _rows(db, document["id"])
    assert first == (row.qa_id, 1)
    assert identity() == first  # önbellekten

    remove_answer(db, qa_id=row.qa_id, answer_version=1)
    db.commit()
    assert identity() == (row.qa_id, 2)


def test_answer_that_is_not_stored_has_no_identity(as_member, document) -> None:
    """Yalnızca noktalama olan sorunun cevabı saklanmaz; bildirilecek bir kayıt yoktur."""
    body = _ask(as_member, document["id"], "?").json()

    assert (body["qa_id"], body["answer_version"]) == (None, None)


# --- FR-26: önceki sürümün cevapları tekrar kullanılmaz ------------------------------------------
def test_replace_marks_old_rows_stale_and_new_version_misses(
    db, as_member, as_moderator, document, make_pdf, fake_llm
) -> None:
    _ask(as_member, document["id"], QUESTION)
    _ask(as_member, document["id"], NOT_COVERED_QUESTION)

    replaced = as_moderator.put(
        f"{API}/documents/{document['id']}/file",
        data={"share_consent": "true"},
        files={
            "file": ("v2.pdf", make_pdf("Yeni", "TCP üç yollu el sıkışması"), "application/pdf")
        },
    )
    assert replaced.status_code == 200, replaced.text

    rows = _rows(db, document["id"])
    assert [(r.document_version, r.is_stale) for r in rows] == [(1, True), (1, True)]

    fake_llm.reply = "Sürüm 2'de TCP [Slayt #2]."
    response = _ask(as_member, document["id"], QUESTION)

    assert response.json()["document_version"] == 2
    assert response.json()["answer_text"] == "Sürüm 2'de TCP [Slayt #2]."
    assert fake_llm.calls == 2
    current = [r for r in _rows(db, document["id"]) if r.document_version == 2]
    assert len(current) == 1
    assert current[0].is_stale is False
    assert current[0].ask_count == 1


def test_stale_row_is_not_reused(db, as_member, document, fake_llm) -> None:
    _ask(as_member, document["id"], QUESTION)
    db.execute(
        update(DocumentQA).where(DocumentQA.document_id == document["id"]).values(is_stale=True)
    )
    db.commit()

    _ask(as_member, document["id"], QUESTION)

    assert fake_llm.calls == 2


# --- find_exact: SELECT kendisi de süzer (isabet UPDATE'indeki ikinci korumadan bağımsız) -------
@pytest.mark.parametrize("flag", ["is_removed", "is_stale"])
def test_find_exact_skips_removed_and_stale_rows(db, as_member, document, flag) -> None:
    _ask(as_member, document["id"], QUESTION)
    (row,) = _rows(db, document["id"])
    key = {"document_id": document["id"], "document_version": 1, "question_hash": row.question_hash}
    assert find_exact(db, **key) == row.qa_id

    db.execute(update(DocumentQA).where(DocumentQA.qa_id == row.qa_id).values({flag: True}))
    db.commit()

    assert find_exact(db, **key) is None


# --- FR-22: kaldırılan dokümanın satırları silinir ----------------------------------------------
def test_removing_document_deletes_its_rows(
    db, as_member, as_moderator, document, course_id, upload, make_pdf
) -> None:
    other = upload(as_moderator, course_id, make_pdf("TCP üç yollu el sıkışması kullanır"))
    _ask(as_member, document["id"], QUESTION)
    _ask(as_member, other.json()["id"], QUESTION)

    response = as_moderator.delete(f"{API}/documents/{document['id']}")

    assert response.status_code == 204
    assert _rows(db, document["id"]) == []
    assert len(_rows(db, other.json()["id"])) == 1


# --- FR-27 ve doğrulama: önbellekte cevap olsa da -------------------------------------------------
def test_cached_answer_requires_login(db, anonymous, as_member, document) -> None:
    _ask(as_member, document["id"], QUESTION)

    response = _ask(anonymous, document["id"], QUESTION)

    assert response.status_code == 401
    assert _rows(db, document["id"])[0].ask_count == 1


def test_cached_answer_is_not_shown_to_non_member(db, as_outsider, as_member, document) -> None:
    _ask(as_member, document["id"], QUESTION)

    response = _ask(as_outsider, document["id"], QUESTION)

    assert response.status_code == 403
    assert _code(response) == "NOT_COMMUNITY_MEMBER"
    assert _rows(db, document["id"])[0].ask_count == 1


def test_removed_document_is_404_even_with_cached_answer(
    db, as_member, as_moderator, document
) -> None:
    _ask(as_member, document["id"], QUESTION)
    as_moderator.delete(f"{API}/documents/{document['id']}")

    response = _ask(as_member, document["id"], QUESTION)

    assert response.status_code == 404
    assert _code(response) == "DOCUMENT_NOT_FOUND"


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
def test_invalid_question_is_422_and_stores_nothing(db, as_member, document, question) -> None:
    response = _ask(as_member, document["id"], question)

    assert response.status_code == 422
    assert _code(response) == "VALIDATION_ERROR"
    assert _rows(db, document["id"]) == []
