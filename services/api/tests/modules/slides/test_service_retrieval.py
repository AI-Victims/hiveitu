"""İndeksleme, silme ve getirme (service): FR-22, FR-23, ADR-0005 §3, ADR-0006 §1."""

import math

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
    assert service.TOP_K == 10  # #231 ölçümü
    assert service.CANDIDATE_LIMIT == 5000


# --- karma arama: vektör + kelime (BM25), RRF (#231) ----------------------------------------------
# Vektörler elle verilir: soru [1, 0], parça [s, √(1−s²)] → kosinüs benzerliği tam olarak s.
# Böylece vektör sırası ile kelime eşleşmesi birbirinden bağımsız kurulur.
QUESTION = "Kayan pencere nedir"
QUESTION_VECTOR = [1.0, 0.0]


def _put(store, slides: list[tuple[str, float]], *, document_id: int = 10, version: int = 1):
    """`(metin, benzerlik)` listesi; slayt numarası listedeki sırası (1'den)."""
    from app.modules.slides.chunking import Chunk

    chunks = [
        Chunk(
            id=f"{document_id}:{version}:{n}:0",
            text=text,
            metadata={
                "course_id": COURSE,
                "deck_id": 1,
                "document_id": document_id,
                "document_version": version,
                "slide_number": n,
            },
        )
        for n, (text, _) in enumerate(slides, start=1)
    ]
    vectors = [[s, math.sqrt(1 - s * s)] for _, s in slides]
    store.upsert(COURSE, chunks, vectors)


def _search(store, *, version: int = 1, **kw) -> service.Retrieval:
    return service.retrieve(
        QUESTION,
        course_id=COURSE,
        document_id=10,
        document_version=version,
        store=store,
        vector=QUESTION_VECTOR,
        **kw,
    )


def _filler(count: int, start: float = 0.90) -> list[tuple[str, float]]:
    """Soruyla ortak kelimesi olmayan, benzerliği azalan parçalar."""
    return [(f"Konu başlığı {i}", round(start - 0.01 * i, 2)) for i in range(count)]


def test_retrieve_returns_ten_chunks_by_default(store) -> None:
    _put(store, _filler(15))

    result = _search(store)

    assert len(result.chunks) == 10


def test_keyword_match_outside_vector_top_ten_is_retrieved(store) -> None:
    # 12. parça vektörde ilk 10'un dışında, ama sorunun kelimelerini içeriyor.
    _put(store, [*_filler(11), ("Kayan pencere protokolü", 0.50)])

    result = _search(store)

    assert len(result.chunks) == 10
    assert 12 in result.slide_numbers


def test_keyword_match_moves_chunk_to_the_front(store) -> None:
    _put(store, [*_filler(3), ("Kayan pencere protokolü", 0.50)])

    result = _search(store)

    assert [hit.chunk.slide_number for hit in result.chunks] == [4, 1, 2, 3]
    assert result.chunks[0].similarity == pytest.approx(0.50)  # benzerlik kosinüs olarak kalır


def test_without_keyword_match_order_is_vector_order(store) -> None:
    _put(store, [("Konu A", 0.60), ("Konu B", 0.80), ("Konu C", 0.70)])

    result = _search(store)

    assert [hit.chunk.slide_number for hit in result.chunks] == [2, 3, 1]


def test_keyword_match_below_threshold_is_not_retrieved(store) -> None:
    # Eşik önce uygulanır: eşik altındaki parça kelimesi eşleşse de bir yer kaplamaz.
    _put(store, [("Konu A", 0.80), ("Konu B", 0.70), ("Konu C", 0.60), ("Kayan pencere", 0.20)])

    result = _search(store, top_k=3)

    assert result.slide_numbers == [1, 2, 3]


def test_only_keyword_match_below_threshold_is_not_covered(store) -> None:
    _put(store, [("Kayan pencere protokolü", 0.20), ("Konu B", 0.10)])

    result = _search(store)

    assert result.is_not_covered


def test_keyword_match_of_another_document_or_version_is_not_retrieved(store) -> None:
    _put(store, [("Kayan pencere protokolü", 0.95)], document_id=20)
    _put(store, [("Kayan pencere protokolü", 0.95)], version=1)
    _put(store, _filler(3), version=2)

    result = _search(store, version=2)

    assert result.slide_numbers == [1, 2, 3]
    assert {hit.chunk.metadata["document_version"] for hit in result.chunks} == {2}
    assert {hit.chunk.metadata["document_id"] for hit in result.chunks} == {10}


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


def test_keyword_idf_uses_every_chunk_of_the_document(store) -> None:
    # "kayan" eşik altındaki dört parçada da geçiyor, "pencere" yalnızca 3. parçada: IDF bütün
    # parçalardan hesaplanınca 3. parça kelime sıralamasında 2.'nin önüne geçer ve RRF'te de öne
    # çıkar (1/63 + 1/61 > 1/62 + 1/62). IDF yalnızca eşiği geçenlerden hesaplansaydı iki kelime
    # eşit değerli olur, vektör sırası kazanırdı: [2, 3, 1].
    _put(
        store,
        [
            ("Konu başlığı", 0.90),
            ("Kayan konu", 0.80),
            ("Pencere konu", 0.70),
            *[("Kayan şerit", 0.10)] * 4,
        ],
    )

    result = _search(store)

    assert [hit.chunk.slide_number for hit in result.chunks] == [3, 2, 1]


def test_rrf_tie_is_won_by_vector_order(store) -> None:
    # 1. parça vektörde 1., kelimede 2.; 2. parça tersi: RRF puanları eşit (1/61 + 1/62).
    _put(store, [("Kayan konu başlığı uzun bir metin", 0.80), ("Kayan pencere", 0.70)])

    result = _search(store)

    assert [hit.chunk.slide_number for hit in result.chunks] == [1, 2]
