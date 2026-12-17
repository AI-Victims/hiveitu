"""Cevaptaki kaynaklara kısa alıntı (#140): `service.answer` ve `service.make_quote`.

Alıntı yalnızca getirilmiş parçadan kesilir; LLM'den alıntı istenmez. Önbellekten dönen
cevapların alıntısı (`stored_citations`) vektör deposundan, dokümanın o sürümünden okunur.
"""

import logging

import pytest

from app.core.llm import LLMResult
from app.modules.slides import service
from app.modules.slides.chunking import Chunk
from app.modules.slides.vector_store import InMemoryStore, ScoredChunk


def _chunk(slide: int, text: str, *, version: int = 2, index: int = 0) -> Chunk:
    meta = {
        "course_id": 7,
        "deck_id": 1,
        "document_id": 10,
        "document_version": version,
        "slide_number": slide,
    }
    return Chunk(id=f"10:{version}:{slide}:{index}", text=text, metadata=meta)


def _hit(slide: int, text: str, *, index: int = 0) -> ScoredChunk:
    return ScoredChunk(_chunk(slide, text, index=index), 0.8)


def _retrieval(*hits: ScoredChunk) -> service.Retrieval:
    return service.Retrieval(document_id=10, document_version=2, chunks=list(hits))


class FakeLLM:
    def __init__(self, text: str) -> None:
        self.text = text
        self.prompts: list[str] = []

    def complete(self, prompt: str, *, system: str | None = None, **kwargs) -> LLMResult:
        self.prompts.append(prompt)
        return LLMResult(self.text, "fake", "fake-1", input_tokens=1, output_tokens=1)


def _quotes(result: service.AnswerResult) -> list[tuple[int, str]]:
    return [(c.slide_number, c.quote) for c in result.citations]


# ---------------------------------------------------------------------------
# make_quote
# ---------------------------------------------------------------------------
def test_quote_max_is_200() -> None:
    assert service.QUOTE_MAX == 200


def test_short_text_is_quoted_whole_with_whitespace_collapsed() -> None:
    assert service.make_quote("  TCP   üç yollu\n el sıkışma  ") == "TCP üç yollu el sıkışma"


def test_long_text_is_cut_at_word_boundary_with_ellipsis() -> None:
    text = " ".join(["kelime"] * 60)  # 419 karakter

    quote = service.make_quote(text)

    assert len(quote) <= service.QUOTE_MAX
    assert quote.endswith("kelime…")
    assert text.startswith(quote[:-1])


def test_text_of_exactly_limit_is_not_cut() -> None:
    text = "a" * service.QUOTE_MAX

    assert service.make_quote(text) == text


def test_single_long_word_is_cut_hard() -> None:
    quote = service.make_quote("x" * 500)

    assert quote == "x" * (service.QUOTE_MAX - 1) + "…"


def test_limit_can_be_given() -> None:
    assert service.make_quote("bir iki üç dört", limit=9) == "bir iki…"


# ---------------------------------------------------------------------------
# answer: alıntı getirilmiş parçadan
# ---------------------------------------------------------------------------
def test_each_page_ref_gets_quote_from_its_retrieved_chunk() -> None:
    llm = FakeLLM("Bağlantı yönelimlidir [Slayt #3]. Üç adımdır [Slayt #5].")

    result = service.answer(
        "TCP nedir?",
        _retrieval(_hit(5, "SYN, SYN-ACK, ACK"), _hit(3, "TCP bağlantı yönelimlidir")),
        llm=llm,
    )

    assert result.page_refs == [3, 5]
    assert _quotes(result) == [(3, "TCP bağlantı yönelimlidir"), (5, "SYN, SYN-ACK, ACK")]


def test_quote_comes_from_highest_ranked_chunk_of_the_slide() -> None:
    llm = FakeLLM("Üç adımdır [Slayt #5].")

    result = service.answer(
        "TCP nedir?",
        _retrieval(_hit(5, "en ilgili parça", index=1), _hit(5, "slaydın başı", index=0)),
        llm=llm,
    )

    assert _quotes(result) == [(5, "en ilgili parça")]


def test_retrieved_but_unreferenced_slide_gets_no_quote() -> None:
    llm = FakeLLM("Üç adımdır [Slayt #5].")

    result = service.answer(
        "TCP nedir?", _retrieval(_hit(3, "başka slayt"), _hit(5, "el sıkışma")), llm=llm
    )

    assert _quotes(result) == [(5, "el sıkışma")]


def test_reference_to_unretrieved_slide_gets_no_quote() -> None:
    llm = FakeLLM("Üç adımdır [Slayt #5] [Slayt #99].")

    result = service.answer("TCP nedir?", _retrieval(_hit(5, "el sıkışma")), llm=llm)

    assert _quotes(result) == [(5, "el sıkışma")]


def test_answer_without_valid_refs_has_no_citations(caplog: pytest.LogCaptureFixture) -> None:
    llm = FakeLLM("Referanssız cevap.")

    with caplog.at_level(logging.WARNING, logger="app.modules.slides.service"):
        result = service.answer("TCP nedir?", _retrieval(_hit(5, "el sıkışma")), llm=llm)

    assert result.citations == []


def test_long_chunk_quote_is_shortened() -> None:
    llm = FakeLLM("Uzun [Slayt #4].")
    text = " ".join(["paket"] * 100)

    result = service.answer("Ne?", _retrieval(_hit(4, text)), llm=llm)

    ((slide, quote),) = _quotes(result)
    assert slide == 4
    assert len(quote) <= service.QUOTE_MAX
    assert quote.endswith("…")


def test_not_covered_retrieval_has_no_citations() -> None:
    result = service.answer("Ne?", _retrieval(), llm=FakeLLM(""))

    assert result.citations == []


def test_not_covered_reply_from_llm_has_no_citations() -> None:
    llm = FakeLLM(service.NOT_COVERED_ANSWER)

    result = service.answer("Ne?", _retrieval(_hit(5, "el sıkışma")), llm=llm)

    assert result.is_not_covered
    assert result.citations == []


def test_quote_is_not_requested_from_llm() -> None:
    llm = FakeLLM("Üç adımdır [Slayt #5].")

    service.answer("TCP nedir?", _retrieval(_hit(5, "el sıkışma")), llm=llm)

    assert "alıntı" not in llm.prompts[0].lower()
    assert "quote" not in llm.prompts[0].lower()


# ---------------------------------------------------------------------------
# stored_citations: önbellekten dönen cevaplar
# ---------------------------------------------------------------------------
def _store(*chunks: Chunk) -> InMemoryStore:
    store = InMemoryStore()
    store.upsert(7, list(chunks), [[1.0, 0.0]] * len(chunks))
    return store


def test_stored_citations_quote_first_chunk_of_each_slide() -> None:
    store = _store(
        _chunk(3, "slayt 3 devamı", index=1),
        _chunk(3, "slayt 3 başı", index=0),
        _chunk(5, "slayt 5"),
        _chunk(6, "atıf yok"),
    )

    citations = service.stored_citations(
        course_id=7, document_id=10, document_version=2, page_refs=[3, 5], store=store
    )

    assert [(c.slide_number, c.quote) for c in citations] == [
        (3, "slayt 3 başı"),
        (5, "slayt 5"),
    ]


def test_stored_citations_ignore_other_versions() -> None:
    store = _store(_chunk(3, "eski sürüm", version=1), _chunk(5, "güncel"))

    citations = service.stored_citations(
        course_id=7, document_id=10, document_version=2, page_refs=[3, 5], store=store
    )

    assert [(c.slide_number, c.quote) for c in citations] == [(5, "güncel")]


def test_stored_citations_without_page_refs_do_not_touch_store() -> None:
    class NoStore:
        def slide_texts(self, *args, **kwargs):
            raise AssertionError("depo çağrılmamalı")

    citations = service.stored_citations(
        course_id=7, document_id=10, document_version=2, page_refs=[], store=NoStore()
    )

    assert citations == []


def test_stored_citations_store_error_is_logged_and_empty(
    caplog: pytest.LogCaptureFixture,
) -> None:
    class BrokenStore:
        def slide_texts(self, *args, **kwargs):
            raise RuntimeError("chroma kapalı")

    with caplog.at_level(logging.ERROR, logger="app.modules.slides.service"):
        citations = service.stored_citations(
            course_id=7, document_id=10, document_version=2, page_refs=[3], store=BrokenStore()
        )

    assert citations == []
    assert "document_id=10" in caplog.text
