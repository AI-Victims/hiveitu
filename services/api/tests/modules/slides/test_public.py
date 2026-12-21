"""#41'in kullanacağı açık arayüz (public.py) ve uçtan uca akış (fake embedder/store/LLM)."""

from app.modules.slides import public


def test_public_api_exports() -> None:
    assert set(public.__all__) == {
        "AnswerResult",
        "NOT_COVERED_ANSWER",
        "RemovedAnswer",
        "ReportableAnswer",
        "Retrieval",
        "answer",
        "delete_answer_vector",
        "delete_document_vectors",
        "get_embedder",
        "get_reportable_answers",
        "index_document",
        "remove_answer",
        "retrieve",
    }


def test_index_retrieve_answer_flow_through_public_api(store, embedder, reader_for) -> None:
    public.index_document(
        b"%PDF",
        course_id=1,
        deck_id=1,
        document_id=5,
        document_version=1,
        embedder=embedder,
        store=store,
        reader_factory=reader_for("Kapak", "TCP üç yollu el sıkışması"),
    )

    covered = public.retrieve(
        "TCP el sıkışması nedir",
        course_id=1,
        document_id=5,
        document_version=1,
        embedder=embedder,
        store=store,
    )
    missing = public.retrieve(
        "Python liste üreteçleri",
        course_id=1,
        document_id=5,
        document_version=1,
        embedder=embedder,
        store=store,
    )

    assert covered.slide_numbers == [2]
    result = public.answer("Python liste üreteçleri", missing)
    assert result.is_not_covered
    assert result.answer_text == public.NOT_COVERED_ANSWER
