"""Vektör depoları: InMemoryStore ve sahte `chromadb` ile ChromaStore."""

import sys
import types

import pytest

from app.modules.slides.chunking import Chunk
from app.modules.slides.vector_store import ChromaStore, InMemoryStore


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
