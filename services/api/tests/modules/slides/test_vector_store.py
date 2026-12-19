"""Vektör depoları: InMemoryStore, ChromaStore ve soru önbelleği vektörleri (sahte `chromadb`)."""

import sys
import types

import pytest

from app.modules.slides.chunking import Chunk
from app.modules.slides.vector_store import (
    ChromaQuestionVectors,
    ChromaStore,
    InMemoryQuestionVectors,
    InMemoryStore,
)


def _chunk(document_id: int, version: int, slide: int, text: str = "t") -> Chunk:
    meta = {
        "course_id": 1,
        "deck_id": 1,
        "document_id": document_id,
        "document_version": version,
        "slide_number": slide,
    }
    return Chunk(id=f"{document_id}:{version}:{slide}:0", text=text, metadata=meta)


# ---------------------------------------------------------------------------
# InMemoryStore
# ---------------------------------------------------------------------------
def test_in_memory_query_filters_by_document_and_version_and_sorts() -> None:
    store = InMemoryStore()
    store.upsert(
        1,
        [_chunk(10, 1, 1), _chunk(10, 1, 2), _chunk(10, 2, 1), _chunk(20, 1, 1)],
        [[1.0, 0.0], [0.6, 0.8], [1.0, 0.0], [1.0, 0.0]],
    )

    hits = store.query(1, [1.0, 0.0], document_id=10, document_version=1, k=5)

    assert [h.chunk.id for h in hits] == ["10:1:1:0", "10:1:2:0"]
    assert hits[0].similarity == pytest.approx(1.0)
    assert hits[1].similarity == pytest.approx(0.6)


def test_in_memory_query_respects_k_and_course() -> None:
    store = InMemoryStore()
    store.upsert(1, [_chunk(10, 1, s) for s in range(1, 5)], [[1.0, 0.0]] * 4)

    assert len(store.query(1, [1.0, 0.0], document_id=10, document_version=1, k=2)) == 2
    assert store.query(2, [1.0, 0.0], document_id=10, document_version=1, k=2) == []


def test_in_memory_upsert_replaces_same_id() -> None:
    store = InMemoryStore()
    store.upsert(1, [_chunk(10, 1, 1, "eski")], [[1.0, 0.0]])
    store.upsert(1, [_chunk(10, 1, 1, "yeni")], [[1.0, 0.0]])

    (hit,) = store.query(1, [1.0, 0.0], document_id=10, document_version=1, k=5)
    assert hit.chunk.text == "yeni"


def test_in_memory_delete_all_versions_or_keep_one() -> None:
    store = InMemoryStore()
    store.upsert(1, [_chunk(10, 1, 1), _chunk(10, 2, 1), _chunk(20, 1, 1)], [[1.0, 0.0]] * 3)

    store.delete(1, document_id=10, older_than=2)
    assert store.query(1, [1.0, 0.0], document_id=10, document_version=1, k=5) == []
    assert len(store.query(1, [1.0, 0.0], document_id=10, document_version=2, k=5)) == 1

    store.delete(1, document_id=10)
    assert store.query(1, [1.0, 0.0], document_id=10, document_version=2, k=5) == []
    assert len(store.query(1, [1.0, 0.0], document_id=20, document_version=1, k=5)) == 1


def test_in_memory_delete_with_older_than_removes_only_older_versions() -> None:
    store = InMemoryStore()
    store.upsert(1, [_chunk(10, v, 1) for v in (1, 2, 3)] + [_chunk(20, 1, 1)], [[1.0, 0.0]] * 4)

    store.delete(1, document_id=10, older_than=2)

    def remaining(document_id: int, version: int) -> int:
        return len(
            store.query(1, [1.0, 0.0], document_id=document_id, document_version=version, k=5)
        )

    assert remaining(10, 1) == 0
    assert remaining(10, 2) == 1
    assert remaining(10, 3) == 1  # daha yeni sürüm silinmez
    assert remaining(20, 1) == 1


def test_in_memory_delete_with_version_removes_only_that_version() -> None:
    store = InMemoryStore()
    store.upsert(1, [_chunk(10, v, 1) for v in (1, 2)] + [_chunk(20, 2, 1)], [[1.0, 0.0]] * 3)

    store.delete(1, document_id=10, version=2)

    def remaining(document_id: int, version: int) -> int:
        return len(
            store.query(1, [1.0, 0.0], document_id=document_id, document_version=version, k=5)
        )

    assert remaining(10, 1) == 1
    assert remaining(10, 2) == 0
    assert remaining(20, 2) == 1


def test_delete_rejects_version_together_with_older_than() -> None:
    with pytest.raises(ValueError):
        InMemoryStore().delete(1, document_id=10, version=2, older_than=2)
    with pytest.raises(ValueError):
        ChromaStore(path="p").delete(1, document_id=10, version=2, older_than=2)


# ---------------------------------------------------------------------------
# ChromaStore (sahte chromadb)
# ---------------------------------------------------------------------------
class _FakeCollection:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.query_result: dict = {
            "ids": [[]],
            "documents": [[]],
            "metadatas": [[]],
            "distances": [[]],
        }

    def upsert(self, **kwargs) -> None:
        self.calls.append(("upsert", kwargs))

    def query(self, **kwargs) -> dict:
        self.calls.append(("query", kwargs))
        return self.query_result

    def delete(self, **kwargs) -> None:
        self.calls.append(("delete", kwargs))

    def get(self, **kwargs) -> dict:
        self.calls.append(("get", kwargs))
        return self.get_result

    get_result: dict = {"ids": [], "documents": [], "metadatas": []}


class _FakeClient:
    instances: list["_FakeClient"] = []

    def __init__(self, path: str) -> None:
        self.path = path
        self.collections: dict[str, _FakeCollection] = {}
        self.created_with: dict[str, dict] = {}
        _FakeClient.instances.append(self)

    def get_or_create_collection(self, name: str, metadata: dict) -> _FakeCollection:
        self.created_with[name] = metadata
        return self.collections.setdefault(name, _FakeCollection())


@pytest.fixture
def fake_chromadb(monkeypatch: pytest.MonkeyPatch) -> type[_FakeClient]:
    _FakeClient.instances = []
    module = types.ModuleType("chromadb")
    module.PersistentClient = _FakeClient
    monkeypatch.setitem(sys.modules, "chromadb", module)
    return _FakeClient


def test_chroma_client_is_created_lazily_once_with_configured_path(fake_chromadb) -> None:
    store = ChromaStore()
    assert fake_chromadb.instances == []

    store.upsert(5, [_chunk(10, 1, 1)], [[1.0, 0.0]])
    store.delete(5, document_id=10)

    (client,) = fake_chromadb.instances
    assert client.path == "./data/chroma"


def test_chroma_uses_per_course_cosine_collection(fake_chromadb) -> None:
    store = ChromaStore(path="chroma-dir")
    chunk = _chunk(10, 1, 3, "metin")

    store.upsert(5, [chunk], [[1.0, 0.0]])

    client = fake_chromadb.instances[0]
    assert client.created_with == {"course_5": {"hnsw:space": "cosine"}}
    name, kwargs = client.collections["course_5"].calls[0]
    assert name == "upsert"
    assert kwargs == {
        "ids": [chunk.id],
        "embeddings": [[1.0, 0.0]],
        "documents": ["metin"],
        "metadatas": [chunk.metadata],
    }


def test_chroma_upsert_with_no_chunks_does_nothing(fake_chromadb) -> None:
    ChromaStore(path="p").upsert(5, [], [])

    assert fake_chromadb.instances == []


def test_chroma_query_filters_and_converts_distance_to_similarity(fake_chromadb) -> None:
    store = ChromaStore(path="p")
    collection = store._collection(5)
    meta = _chunk(10, 2, 4).metadata
    collection.query_result = {
        "ids": [["10:2:4:0"]],
        "documents": [["parça"]],
        "metadatas": [[meta]],
        "distances": [[0.25]],
    }

    (hit,) = store.query(5, [0.1, 0.2], document_id=10, document_version=2, k=5)

    assert hit.chunk == Chunk(id="10:2:4:0", text="parça", metadata=meta)
    assert hit.similarity == pytest.approx(0.75)
    _, kwargs = collection.calls[-1]
    assert kwargs["query_embeddings"] == [[0.1, 0.2]]
    assert kwargs["n_results"] == 5
    assert kwargs["where"] == {"$and": [{"document_id": 10}, {"document_version": 2}]}


def test_chroma_delete_builds_where_filters(fake_chromadb) -> None:
    store = ChromaStore(path="p")

    store.delete(5, document_id=10, older_than=3)
    store.delete(5, document_id=10)
    store.delete(5, document_id=10, version=4)

    calls = fake_chromadb.instances[0].collections["course_5"].calls
    assert calls == [
        ("delete", {"where": {"$and": [{"document_id": 10}, {"document_version": {"$lt": 3}}]}}),
        ("delete", {"where": {"document_id": 10}}),
        ("delete", {"where": {"$and": [{"document_id": 10}, {"document_version": 4}]}}),
    ]


# ---------------------------------------------------------------------------
# Soru önbelleği vektörleri (#41 PR B; ADR-0006 §2)
# ---------------------------------------------------------------------------
def _ids(hits: list[tuple[int, float]]) -> list[int]:
    return [qa_id for qa_id, _ in hits]


def test_in_memory_question_vectors_filter_sort_and_limit() -> None:
    vectors = InMemoryQuestionVectors()
    vectors.upsert(1, 11, [1.0, 0.0], document_id=10, document_version=1)
    vectors.upsert(1, 12, [0.6, 0.8], document_id=10, document_version=1)
    vectors.upsert(1, 13, [1.0, 0.0], document_id=10, document_version=2)
    vectors.upsert(1, 14, [1.0, 0.0], document_id=20, document_version=1)
    vectors.upsert(2, 15, [1.0, 0.0], document_id=10, document_version=1)

    hits = vectors.query(1, [1.0, 0.0], document_id=10, document_version=1, k=5)

    assert _ids(hits) == [11, 12]
    assert hits[0][1] == pytest.approx(1.0)
    assert hits[1][1] == pytest.approx(0.6)
    assert _ids(vectors.query(1, [1.0, 0.0], document_id=10, document_version=1, k=1)) == [11]


def test_in_memory_question_vectors_upsert_replaces_same_qa_id() -> None:
    vectors = InMemoryQuestionVectors()
    vectors.upsert(1, 11, [1.0, 0.0], document_id=10, document_version=1)
    vectors.upsert(1, 11, [0.0, 1.0], document_id=10, document_version=1)

    (hit,) = vectors.query(1, [0.0, 1.0], document_id=10, document_version=1, k=5)
    assert hit == (11, pytest.approx(1.0))


def test_in_memory_question_vectors_delete_by_answer_document_or_older_version() -> None:
    vectors = InMemoryQuestionVectors()
    for qa_id, document_id, version in [(1, 10, 1), (2, 10, 1), (3, 10, 2), (4, 20, 1)]:
        vectors.upsert(1, qa_id, [1.0, 0.0], document_id=document_id, document_version=version)

    def remaining(document_id: int, version: int) -> list[int]:
        q = vectors.query(1, [1.0, 0.0], document_id=document_id, document_version=version, k=9)
        return sorted(_ids(q))

    vectors.delete(1, qa_id=1)
    assert remaining(10, 1) == [2]
    vectors.delete(1, document_id=10, older_than_version=2)
    assert (remaining(10, 1), remaining(10, 2)) == ([], [3])
    vectors.delete(1, document_id=10)
    assert (remaining(10, 2), remaining(20, 1)) == ([], [4])


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"qa_id": 1, "document_id": 10},
        {"older_than_version": 2},
        {"qa_id": 1, "older_than_version": 2},
    ],
)
def test_question_vectors_delete_rejects_ambiguous_args(kwargs) -> None:
    with pytest.raises(ValueError):
        InMemoryQuestionVectors().delete(1, **kwargs)
    with pytest.raises(ValueError):
        ChromaQuestionVectors(ChromaStore(path="p")).delete(1, **kwargs)


class _SubclassedStore(InMemoryStore):
    """Testlerdeki `LockedStore` / `RecordingStore` gibi: kendi `__init__`'i `super()` çağırır."""

    def __init__(self) -> None:
        super().__init__()
        self.extra = True


@pytest.mark.parametrize("store_class", [InMemoryStore, _SubclassedStore])
def test_in_memory_store_returns_the_same_question_vectors_every_time(store_class) -> None:
    store = store_class()
    first = store.question_vectors()
    first.upsert(1, 11, [1.0, 0.0], document_id=10, document_version=1)

    second = store.question_vectors()

    assert second is first
    assert _ids(second.query(1, [1.0, 0.0], document_id=10, document_version=1, k=5)) == [11]
    assert InMemoryStore().question_vectors() is not first  # depo başına bir örnek


def test_chroma_question_vectors_share_the_store_client(fake_chromadb) -> None:
    store = ChromaStore(path="chroma-dir")
    vectors = store.question_vectors()
    assert store.question_vectors() is vectors

    store.upsert(5, [_chunk(10, 1, 1)], [[1.0, 0.0]])
    vectors.upsert(5, 11, [1.0, 0.0], document_id=10, document_version=1)

    (client,) = fake_chromadb.instances
    assert client.created_with == {
        "course_5": {"hnsw:space": "cosine"},
        "qcache_course_5": {"hnsw:space": "cosine"},
    }
    name, kwargs = client.collections["qcache_course_5"].calls[0]
    assert name == "upsert"
    assert kwargs == {
        "ids": ["11"],
        "embeddings": [[1.0, 0.0]],
        "metadatas": [{"document_id": 10, "document_version": 1}],
    }


def test_chroma_question_vectors_query_filters_and_converts(fake_chromadb) -> None:
    vectors = ChromaStore(path="p").question_vectors()
    collection = vectors._collection(5)
    collection.query_result = {"ids": [["11", "12"]], "distances": [[0.05, 0.25]]}

    hits = vectors.query(5, [0.1, 0.2], document_id=10, document_version=2, k=3)

    assert hits == [(11, pytest.approx(0.95)), (12, pytest.approx(0.75))]
    _, kwargs = collection.calls[-1]
    assert kwargs == {
        "query_embeddings": [[0.1, 0.2]],
        "n_results": 3,
        "where": {"$and": [{"document_id": 10}, {"document_version": 2}]},
        "include": ["distances"],
    }


def test_chroma_question_vectors_delete_builds_filters(fake_chromadb) -> None:
    vectors = ChromaStore(path="p").question_vectors()

    vectors.delete(5, qa_id=11)
    vectors.delete(5, document_id=10)
    vectors.delete(5, document_id=10, older_than_version=3)

    calls = fake_chromadb.instances[0].collections["qcache_course_5"].calls
    assert calls == [
        ("delete", {"ids": ["11"]}),
        ("delete", {"where": {"document_id": 10}}),
        ("delete", {"where": {"$and": [{"document_id": 10}, {"document_version": {"$lt": 3}}]}}),
    ]


# ---------------------------------------------------------------------------
# slide_texts (#140): önbellekten dönen cevabın alıntısı için
# ---------------------------------------------------------------------------
def _part(document_id: int, version: int, slide: int, index: int, text: str) -> Chunk:
    chunk = _chunk(document_id, version, slide, text)
    return Chunk(id=f"{document_id}:{version}:{slide}:{index}", text=text, metadata=chunk.metadata)


def test_in_memory_slide_texts_filter_by_document_version_and_slide_in_chunk_order() -> None:
    store = InMemoryStore()
    chunks = [
        _part(10, 2, 3, 10, "3/10"),
        _part(10, 2, 3, 2, "3/2"),
        _part(10, 2, 3, 0, "3/0"),
        _part(10, 2, 5, 0, "5/0"),
        _part(10, 2, 6, 0, "istenmedi"),
        _part(10, 1, 5, 0, "eski sürüm"),
        _part(20, 2, 5, 0, "başka doküman"),
    ]
    store.upsert(1, chunks, [[1.0, 0.0]] * len(chunks))

    texts = store.slide_texts(1, document_id=10, document_version=2, slide_numbers=[3, 5, 9])

    assert texts == {3: ["3/0", "3/2", "3/10"], 5: ["5/0"]}
    assert store.slide_texts(2, document_id=10, document_version=2, slide_numbers=[3]) == {}


def test_chroma_slide_texts_filters_in_store_and_orders_chunks(fake_chromadb) -> None:
    store = ChromaStore(path="p")
    collection = store._collection(5)
    collection.get_result = {
        "ids": ["10:2:3:10", "10:2:5:0", "10:2:3:2"],
        "documents": ["3/10", "5/0", "3/2"],
        "metadatas": [{"slide_number": 3}, {"slide_number": 5}, {"slide_number": 3}],
    }

    texts = store.slide_texts(5, document_id=10, document_version=2, slide_numbers=[3, 5])

    assert texts == {3: ["3/2", "3/10"], 5: ["5/0"]}
    name, kwargs = collection.calls[-1]
    assert name == "get"
    assert kwargs == {
        "where": {
            "$and": [
                {"document_id": 10},
                {"document_version": 2},
                {"slide_number": {"$in": [3, 5]}},
            ]
        },
        "include": ["documents", "metadatas"],
    }


def test_chroma_slide_texts_without_slides_does_not_open_client(fake_chromadb) -> None:
    assert (
        ChromaStore(path="p").slide_texts(5, document_id=10, document_version=2, slide_numbers=[])
        == {}
    )
    assert fake_chromadb.instances == []


# ---------------------------------------------------------------------------
# #358: tek slayt süzgeci ve soru vektörlerinde komut imzası
# ---------------------------------------------------------------------------
def test_in_memory_query_can_be_limited_to_one_slide() -> None:
    store = InMemoryStore()
    chunks = [_chunk(10, 2, 3), _chunk(10, 2, 4), _chunk(10, 1, 3)]
    store.upsert(1, chunks, [[1.0, 0.0], [1.0, 0.0], [1.0, 0.0]])

    hits = store.query(1, [1.0, 0.0], document_id=10, document_version=2, k=5, slide_number=3)

    assert [h.chunk.id for h in hits] == ["10:2:3:0"]


def test_chroma_query_adds_the_slide_filter_only_when_asked(fake_chromadb) -> None:
    store = ChromaStore(path="p")
    collection = store._collection(5)

    store.query(5, [0.1, 0.2], document_id=10, document_version=2, k=5, slide_number=4)

    _, kwargs = collection.calls[-1]
    assert kwargs["where"] == {
        "$and": [{"document_id": 10}, {"document_version": 2}, {"slide_number": 4}]
    }


def test_chroma_question_vector_upsert_writes_the_signature_only_when_given(fake_chromadb) -> None:
    vectors = ChromaStore(path="p").question_vectors()
    collection = vectors._collection(5)

    vectors.upsert(
        5, 11, [1.0, 0.0], document_id=10, document_version=1, command_signature="biçim=ai"
    )
    vectors.upsert(5, 12, [1.0, 0.0], document_id=10, document_version=1, command_signature="")

    (_, first), (_, second) = collection.calls
    assert first["metadatas"] == [
        {"document_id": 10, "document_version": 1, "command_signature": "biçim=ai"}
    ]
    assert second["metadatas"] == [{"document_id": 10, "document_version": 1}]


def test_chroma_commanded_question_query_filters_by_signature(fake_chromadb) -> None:
    vectors = ChromaStore(path="p").question_vectors()
    collection = vectors._collection(5)
    collection.query_result = {"ids": [["11"]], "distances": [[0.05]]}

    hits = vectors.query(
        5, [0.1, 0.2], document_id=10, document_version=2, k=3, command_signature="slayt=2"
    )

    assert hits == [(11, pytest.approx(0.95))]
    _, kwargs = collection.calls[-1]
    assert kwargs["n_results"] == 3
    assert kwargs["where"] == {
        "$and": [{"document_id": 10}, {"document_version": 2}, {"command_signature": "slayt=2"}]
    }


def test_chroma_plain_question_query_overfetches_and_keeps_unsigned(fake_chromadb) -> None:
    vectors = ChromaStore(path="p").question_vectors()
    collection = vectors._collection(5)
    collection.query_result = {
        "ids": [["1", "2", "3", "4", "5", "6"]],
        "distances": [[0.0, 0.01, 0.02, 0.1, 0.2, 0.3]],
        "metadatas": [
            [
                {"document_id": 10, "document_version": 2, "command_signature": "biçim=ai"},
                {"document_id": 10, "document_version": 2, "command_signature": "slayt=2"},
                {"document_id": 10, "document_version": 2, "command_signature": "biçim=basit"},
                {"document_id": 10, "document_version": 2},  # eski: alan yok
                {"document_id": 10, "document_version": 2, "command_signature": ""},
                {"document_id": 10, "document_version": 2},
            ]
        ],
    }

    hits = vectors.query(
        5, [0.1, 0.2], document_id=10, document_version=2, k=2, command_signature=""
    )

    assert _ids(hits) == [4, 5]
    _, kwargs = collection.calls[-1]
    assert kwargs["n_results"] == 2 * 4
    assert kwargs["where"] == {"$and": [{"document_id": 10}, {"document_version": 2}]}
    assert "metadatas" in kwargs["include"]


def test_real_chroma_signature_filter_skips_vectors_without_the_field(tmp_path) -> None:
    """Gerçek Chroma: alanı olmayan (eski) vektör komutlu `where` ile gelmez, komutsuzda gelir.

    CI `ai` extra'sını kurmaz; `chromadb` yoksa bu test atlanır (yerelde çalışır).
    """
    pytest.importorskip("chromadb")
    vectors = ChromaStore(path=str(tmp_path)).question_vectors()
    vectors.upsert(5, 1, [1.0, 0.0], document_id=10, document_version=1)  # eski biçim
    vectors.upsert(
        5, 2, [1.0, 0.0], document_id=10, document_version=1, command_signature="biçim=basit"
    )

    commanded = vectors.query(
        5, [1.0, 0.0], document_id=10, document_version=1, k=3, command_signature="biçim=basit"
    )
    plain = vectors.query(
        5, [1.0, 0.0], document_id=10, document_version=1, k=3, command_signature=""
    )

    assert _ids(commanded) == [2]
    assert _ids(plain) == [1]
