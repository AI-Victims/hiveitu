"""Parça vektörlerinin deposu (ADR-0005 §1, ADR-0006 §1.1–1.2).

Her dersin parçaları ayrı bir koleksiyondadır (`course_<course_id>`). Sorgu her zaman tek
bir dokümanın tek bir sürümüyle sınırlıdır (FR-23). `ChromaStore` koleksiyonları kosinüs
uzaklığıyla açar (Chroma'nın varsayılanı L2); benzerlik = 1 − uzaklık.
"""

import math
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.config import get_settings

from .chunking import Chunk


@dataclass(frozen=True)
class ScoredChunk:
    chunk: Chunk
    similarity: float


class VectorStore(Protocol):
    def upsert(self, course_id: int, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...

    def query(
        self,
        course_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        k: int,
    ) -> list[ScoredChunk]:
        """En benzer `k` parça, benzerliği yüksekten düşüğe."""
        ...

    def delete(self, course_id: int, *, document_id: int, keep_version: int | None = None) -> None:
        """Dokümanın parçalarını siler.

        `keep_version` verilirse yalnızca ondan eski sürümlerin parçaları silinir; o sürüm ve
        daha yenileri kalır. Verilmezse tüm sürümler silinir.
        """
        ...


def collection_name(course_id: int) -> str:
    return f"course_{course_id}"


class InMemoryStore:
    """Testler için: aynı arayüz, süreç belleğinde."""

    def __init__(self) -> None:
        self._items: dict[int, dict[str, tuple[Chunk, list[float]]]] = {}

    def upsert(self, course_id: int, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        items = self._items.setdefault(course_id, {})
        for chunk, vector in zip(chunks, vectors, strict=True):
            items[chunk.id] = (chunk, vector)

    def query(
        self,
        course_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        k: int,
    ) -> list[ScoredChunk]:
        hits = [
            ScoredChunk(chunk, _cosine(vector, stored))
            for chunk, stored in self._items.get(course_id, {}).values()
            if chunk.metadata["document_id"] == document_id
            and chunk.metadata["document_version"] == document_version
        ]
        hits.sort(key=lambda h: h.similarity, reverse=True)
        return hits[:k]

    def delete(self, course_id: int, *, document_id: int, keep_version: int | None = None) -> None:
        items = self._items.get(course_id, {})
        for chunk_id, (chunk, _) in list(items.items()):
            if chunk.metadata["document_id"] == document_id and (
                keep_version is None or chunk.metadata["document_version"] < keep_version
            ):
                del items[chunk_id]


def _cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0


class ChromaStore:
    """Chroma (kalıcı, `settings.chroma_path`). `chromadb` ilk kullanımda import edilir."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or get_settings().chroma_path
        self._client: Any = None

    def _collection(self, course_id: int) -> Any:
        if self._client is None:
            import chromadb

            self._client = chromadb.PersistentClient(path=self.path)
        return self._client.get_or_create_collection(
            name=collection_name(course_id), metadata={"hnsw:space": "cosine"}
        )

    def upsert(self, course_id: int, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        if not chunks:
            return
        self._collection(course_id).upsert(
            ids=[c.id for c in chunks],
            embeddings=vectors,
            documents=[c.text for c in chunks],
            metadatas=[c.metadata for c in chunks],
        )

    def query(
        self,
        course_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        k: int,
    ) -> list[ScoredChunk]:
        result = self._collection(course_id).query(
            query_embeddings=[vector],
            n_results=k,
            where={"$and": [{"document_id": document_id}, {"document_version": document_version}]},
            include=["documents", "metadatas", "distances"],
        )
        rows = zip(
            result["ids"][0],
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
            strict=True,
        )
        return [
            ScoredChunk(Chunk(id=i, text=text, metadata=dict(meta)), 1.0 - distance)
            for i, text, meta, distance in rows
        ]

    def delete(self, course_id: int, *, document_id: int, keep_version: int | None = None) -> None:
        where: dict[str, Any] = {"document_id": document_id}
        if keep_version is not None:
            where = {"$and": [where, {"document_version": {"$lt": keep_version}}]}
        self._collection(course_id).delete(where=where)
