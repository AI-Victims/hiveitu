"""İndeksleme, silme ve getirme (service): FR-22, FR-23, ADR-0005 §3, ADR-0006 §1."""

import pytest

from app.modules.slides import service
from app.modules.slides.embedding import SentenceTransformerEmbedder
from app.modules.slides.vector_store import ChromaStore

COURSE = 7


@pytest.fixture
def index(store, embedder, reader_for):
    def _index(document_id: int, version: int, *texts: str) -> int:
        return service.index_document(
            b"%PDF",
            course_id=COURSE,
            deck_id=1,
            document_id=document_id,
            document_version=version,
            embedder=embedder,
            store=store,
            reader_factory=reader_for(*texts),
        )

    return _index


@pytest.fixture
def ask(store, embedder):
    def _ask(question: str, document_id: int, version: int, **kw) -> service.Retrieval:
        return service.retrieve(
            question,
            course_id=COURSE,
            document_id=document_id,
            document_version=version,
            embedder=embedder,
            store=store,
            **kw,
        )

    return _ask


def test_index_document_returns_number_of_chunks(index) -> None:
    assert index(10, 1, "TCP el sıkışması", "", "UDP bağlantısız") == 2


def test_retrieve_returns_matching_slides_of_opened_document(index, ask) -> None:
    index(10, 1, "TCP üç yollu el sıkışması", "Veritabanı normal formları")

    result = ask("TCP el sıkışması nedir", 10, 1)

    assert not result.is_not_covered
    assert result.slide_numbers == [1]
    assert (result.document_id, result.document_version) == (10, 1)
    assert all(hit.similarity >= service.SIMILARITY_THRESHOLD for hit in result.chunks)


def test_retrieve_never_uses_another_document(index, ask) -> None:
    index(10, 1, "Veritabanı normal formları")
    index(20, 1, "TCP üç yollu el sıkışması")

    result = ask("TCP el sıkışması nedir", 10, 1)

    assert result.is_not_covered
    assert result.chunks == []


def test_new_version_replaces_old_version_chunks(index, ask) -> None:
    index(10, 1, "TCP üç yollu el sıkışması")
    index(10, 2, "Giriş", "UDP bağlantısız iletişim")

    old = ask("TCP el sıkışması nedir", 10, 1)
    new = ask("UDP bağlantısız mı", 10, 2)

    assert old.is_not_covered  # eski sürümün parçaları silindi
    assert new.slide_numbers == [2]


def test_late_finishing_older_index_keeps_newer_version(index, ask, store) -> None:
    # v2'nin indekslemesi v3'ünkünden sonra biterse v3'ün parçaları silinmemeli.
    index(10, 3, "UDP bağlantısız iletişim")
    index(10, 2, "TCP üç yollu el sıkışması")

    result = ask("UDP bağlantısız mı", 10, 3)

    assert result.slide_numbers == [1]
    versions = {c.metadata["document_version"] for c, _ in store._items[COURSE].values()}
    assert 3 in versions


def test_index_document_without_pruning_keeps_older_version(store, embedder, reader_for, ask):
    # Upload ucu eski sürümü DB commit'inden sonra siler (ADR-0006 §5: önce MySQL).
    for version, text in ((1, "TCP üç yollu el sıkışması"), (2, "UDP bağlantısız iletişim")):
        service.index_document(
            b"%PDF",
            course_id=COURSE,
            deck_id=10,
            document_id=10,
            document_version=version,
            embedder=embedder,
            store=store,
            reader_factory=reader_for(text),
            prune_older=False,
        )

    assert ask("TCP el sıkışması nedir", 10, 1).slide_numbers == [1]
    assert ask("UDP bağlantısız mı", 10, 2).slide_numbers == [1]


def test_index_chunks_indexes_given_chunks_and_prunes_older(store, embedder, index, ask) -> None:
    index(10, 1, "TCP üç yollu el sıkışması")
    chunks, _ = _extra_version(embedder)

    count = service.index_chunks(
        chunks,
        course_id=COURSE,
        document_id=10,
        document_version=2,
        embedder=embedder,
        store=store,
    )

    assert count == 1
    assert ask("TCP el sıkışması", 10, 1).is_not_covered
    assert ask("TCP el sıkışması", 10, 2).slide_numbers == [1]


def test_retrieve_below_threshold_is_not_covered(index, ask) -> None:
    index(10, 1, "TCP üç yollu el sıkışması")

    result = ask("TCP el sıkışması nedir", 10, 1, threshold=0.99)

    assert result.is_not_covered
    assert result.slide_numbers == []


def test_retrieve_respects_top_k(index, ask) -> None:
    index(10, 1, *[f"TCP el sıkışması bölüm {i}" for i in range(8)])

    result = ask("TCP el sıkışması", 10, 1, top_k=3)

    assert len(result.chunks) == 3


def test_delete_document_vectors_removes_every_version(index, ask, store, embedder) -> None:
    index(10, 1, "TCP üç yollu el sıkışması")
    store.upsert(COURSE, *_extra_version(embedder))

    service.delete_document_vectors(course_id=COURSE, document_id=10, store=store)

    assert ask("TCP el sıkışması", 10, 1).is_not_covered
    assert ask("TCP el sıkışması", 10, 2).is_not_covered


def _extra_version(embedder):
    from app.modules.slides.chunking import chunk_pages

    chunks = chunk_pages(
        [(1, "TCP el sıkışması")], course_id=COURSE, deck_id=1, document_id=10, document_version=2
    )
    return chunks, embedder.embed([c.text for c in chunks])


def test_defaults_match_decisions() -> None:
    assert service.SIMILARITY_THRESHOLD == 0.35
    assert service.TOP_K == 5


def test_default_dependencies_are_lazy_singletons() -> None:
    service.get_embedder.cache_clear()
    service.get_vector_store.cache_clear()

    assert isinstance(service.get_embedder(), SentenceTransformerEmbedder)
    assert service.get_embedder() is service.get_embedder()
    assert isinstance(service.get_vector_store(), ChromaStore)
    assert service.get_vector_store() is service.get_vector_store()


def test_retrieve_uses_default_dependencies(
    monkeypatch: pytest.MonkeyPatch, store, embedder, reader_for, ask
) -> None:
    monkeypatch.setattr(service, "get_embedder", lambda: embedder)
    monkeypatch.setattr(service, "get_vector_store", lambda: store)
    service.index_document(
        b"%PDF",
        course_id=COURSE,
        deck_id=1,
        document_id=10,
        document_version=1,
        reader_factory=reader_for("TCP el sıkışması"),
    )

    result = service.retrieve(
        "TCP el sıkışması", course_id=COURSE, document_id=10, document_version=1
    )
    service.delete_document_vectors(course_id=COURSE, document_id=10)

    assert result.slide_numbers == [1]
    assert ask("TCP el sıkışması", 10, 1).is_not_covered
