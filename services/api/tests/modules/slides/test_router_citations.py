"""Soru ucunun `citations` alanı (#140): yeni cevap, önbellek isabeti, eski sürüm (FR-23).

Alıntı getirilmiş parçadan kesilir; saklanan cevap dönerken vektör deposundan, dokümanın
güncel sürümünden okunur. Depo hata verirse cevap yine döner, `citations` boş olur.
"""

import pytest

from app.modules.slides.chunking import Chunk

API = "/api/v1/slides"
QUESTION = "TCP el sıkışması nasıl yapılır?"
PAGE_2 = "TCP üç yollu el sıkışması kullanır"
REPLY = "TCP üç yollu el sıkışma kullanır [Slayt #2]."


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm) -> dict:
    pdf = make_pdf("Giriş", PAGE_2, "UDP bağlantısız iletişim")
    response = upload(as_moderator, course_id, pdf)
    assert response.status_code == 201, response.text
    fake_llm.reply = REPLY
    return response.json()


def _ask(client, document_id: int, question: str = QUESTION):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def test_new_answer_has_quote_for_each_page_ref(as_member, document) -> None:
    response = _ask(as_member, document["id"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["page_refs"] == [2]
    assert body["citations"] == [{"slide_number": 2, "quote": PAGE_2}]


def test_not_covered_answer_has_empty_citations(as_member, document, fake_llm) -> None:
    response = _ask(as_member, document["id"], "Fotosentez hangi organelde olur")

    assert response.json()["is_not_covered"] is True
    assert response.json()["citations"] == []
    assert fake_llm.calls == 0


def test_answer_without_refs_has_empty_citations(as_member, document, fake_llm) -> None:
    fake_llm.reply = "Referanssız bir cevap."

    response = _ask(as_member, document["id"])

    assert response.json()["page_refs"] == []
    assert response.json()["citations"] == []


def test_exact_hit_returns_same_citations_without_llm(as_member, document, fake_llm) -> None:
    first = _ask(as_member, document["id"])

    second = _ask(as_member, document["id"])

    assert second.json() == first.json()
    assert second.json()["citations"] == [{"slide_number": 2, "quote": PAGE_2}]
    assert fake_llm.calls == 1


def test_exact_hit_with_store_down_still_answers_without_citations(
    as_member, document, store, fake_llm, caplog
) -> None:
    first = _ask(as_member, document["id"])

    def broken(*args, **kwargs):
        raise RuntimeError("vektör deposu kapalı")

    store.slide_texts = broken
    second = _ask(as_member, document["id"])

    assert second.status_code == 200, second.text
    assert second.json() == {**first.json(), "citations": []}
    assert "alıntı" in caplog.text.lower()


def test_long_page_quote_is_shortened_to_limit(
    as_moderator, as_member, course_id, upload, make_pdf, fake_llm
) -> None:
    # Tek parça (< CHUNK_SIZE) ama alıntı sınırından uzun; sahte embedder için soru kelimeleri.
    long_page = " ".join(["TCP el sıkışması nasıl yapılır"] * 10)
    response = upload(as_moderator, course_id, make_pdf("Giriş", long_page))
    fake_llm.reply = REPLY

    body = _ask(as_member, response.json()["id"]).json()

    assert body["page_refs"] == [2], body
    (citation,) = body["citations"]
    assert citation["slide_number"] == 2
    assert len(citation["quote"]) <= 200
    assert citation["quote"].endswith("…")
    assert long_page.startswith(citation["quote"][:-1])


def test_quote_never_comes_from_older_version(
    as_member, as_moderator, document, store, embedder, make_pdf, course_id, fake_llm
) -> None:
    replaced = as_moderator.put(
        f"{API}/documents/{document['id']}/file",
        data={"share_consent": "true"},
        files={"file": ("v2.pdf", make_pdf("Yeni", "TCP el sıkışması v2"), "application/pdf")},
    )
    assert replaced.status_code == 200, replaced.text
    # Silinemeyen eski sürüm parçası (ADR-0006 §5): sorgulara ve alıntıya girmemeli.
    meta = {
        "course_id": course_id,
        "deck_id": document["id"],
        "document_id": document["id"],
        "document_version": 1,
        "slide_number": 2,
    }
    stale = Chunk(id=f"{document['id']}:1:2:0", text="ESKİ SÜRÜM METNİ", metadata=meta)
    store.upsert(course_id, [stale], embedder.embed([QUESTION]))

    first = _ask(as_member, document["id"])
    second = _ask(as_member, document["id"])  # exact isabet: alıntı depodan okunur

    for response in (first, second):
        assert response.json()["document_version"] == 2
        assert response.json()["citations"] == [{"slide_number": 2, "quote": "TCP el sıkışması v2"}]
