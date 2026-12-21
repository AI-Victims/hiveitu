"""Parça vektörlerinin deposu (ADR-0005 §1, ADR-0006 §1.1–1.2).

Her dersin parçaları ayrı bir koleksiyondadır (`course_<course_id>`). Sorgu her zaman tek
bir dokümanın tek bir sürümüyle sınırlıdır (FR-23). `ChromaStore` koleksiyonları kosinüs
uzaklığıyla açar (Chroma'nın varsayılanı L2); benzerlik = 1 − uzaklık.

Soru önbelleği vektörleri (#41, ADR-0006 §2) ayrı koleksiyondadır (`qcache_course_<course_id>`):
bir `DocumentQA` satırına bir vektör, id = `qa_id`. Her parça deposu kendi soru vektörü deposunu
verir (`question_vectors()`): Chroma'da aynı istemci, bellekte aynı örnek. Böylece parça deposunu
sahtesiyle değiştiren bir test soru vektörlerini de bellekte tutar.

Komut imzası (#358): komutlu sorunun vektörü metadata'da `command_signature` taşır. Komutsuz
vektörlerde bu alan yazılmaz; prod'daki eski vektörlerde de yoktur. Alanı olmayan vektör boş
imzalı (komutsuz) sayılır. Komutlu sorgu imzayla süzülür (alanı olmayan vektör eşitliği
sağlamaz); komutsuz sorgu depoda süzülemez (alan yokluğu sorgulanamaz), bu yüzden
`QUESTION_OVERFETCH` katı aday istenir ve imzalılar okunan metadata'ya göre atılır.
"""

import math
import threading
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.config import get_settings

from .chunking import Chunk

SIGNATURE_KEY = "command_signature"
# Komutsuz soru sorgusunda istenen aday sayısı `k`'nın bu katıdır (komutlu adaylar atılır).
QUESTION_OVERFETCH = 4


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
        slide_number: int | None = None,
    ) -> list[ScoredChunk]:
        """En benzer `k` parça, benzerliği yüksekten düşüğe.

        `slide_number` verilirse yalnızca o slaytın parçaları (#358, `[slayt N]`).
        """
        ...

    def delete(
        self,
        course_id: int,
        *,
        document_id: int,
        older_than: int | None = None,
        version: int | None = None,
    ) -> None:
        """Dokümanın parçalarını siler.

        `older_than` verilirse yalnızca ondan eski sürümlerin parçaları silinir; o sürüm ve
        daha yenileri kalır. `version` verilirse yalnızca o sürüm silinir (yarım kalmış bir
        indekslemenin temizliği). İkisi birlikte verilemez. Hiçbiri yoksa tüm sürümler silinir.
        """
        ...

    def slide_texts(
        self,
        course_id: int,
        *,
        document_id: int,
        document_version: int,
        slide_numbers: list[int],
    ) -> dict[int, list[str]]:
        """Dokümanın bu sürümünde istenen slaytların parça metinleri, parça sırasıyla (#140).

        Benzerlik hesaplamaz; saklanan cevabın alıntısı için okunur. Parçası olmayan slayt
        sonuçta yer almaz.
        """
        ...

    def question_vectors(self) -> "QuestionCacheVectors":
        """Bu depoya ait soru önbelleği vektörleri; her çağrıda aynı örnek."""
        ...


class QuestionCacheVectors(Protocol):
    def upsert(
        self,
        course_id: int,
        qa_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        command_signature: str = "",
    ) -> None:
        """`command_signature` boşsa metadata'ya yazılmaz (eski vektörlerle aynı biçim)."""
        ...

    def query(
        self,
        course_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        k: int,
        command_signature: str | None = None,
    ) -> list[tuple[int, float]]:
        """Dokümanın bu sürümündeki en benzer `k` soru: `(qa_id, benzerlik)`, yüksekten düşüğe.

        `command_signature` verilirse yalnızca o imzalı sorular döner; `""` imzasız (komutsuz)
        soruları, alanı olmayan eski vektörler dahil, seçer. `None` imzaya bakmaz.
        """
        ...

    def delete(
        self,
        course_id: int,
        *,
        qa_id: int | None = None,
        document_id: int | None = None,
        older_than_version: int | None = None,
    ) -> None:
        """Bir cevabın (`qa_id`) ya da bir dokümanın vektörlerini siler.

        `qa_id` ile `document_id`'den tam biri verilir. `older_than_version` yalnızca
        `document_id` ile: o sürümden eski vektörler silinir.
        """
        ...


def _check_delete_args(older_than: int | None, version: int | None) -> None:
    if older_than is not None and version is not None:
        raise ValueError("`older_than` ve `version` birlikte verilemez.")


def _check_question_delete_args(
    qa_id: int | None, document_id: int | None, older_than_version: int | None
) -> None:
    if (qa_id is None) == (document_id is None):
        raise ValueError("`qa_id` ile `document_id`'den tam biri verilmeli.")
    if older_than_version is not None and document_id is None:
        raise ValueError("`older_than_version` yalnızca `document_id` ile verilebilir.")


def _chunk_index(chunk_id: str) -> int:
    """`{document_id}:{version}:{slide}:{index}` biçimindeki parça kimliğinin sırası."""
    return int(chunk_id.rsplit(":", 1)[1])


def _group_by_slide(rows: list[tuple[str, int, str]]) -> dict[int, list[str]]:
    """`(parça_id, slayt, metin)` → slayt başına parça sırasıyla metinler."""
    texts: dict[int, list[str]] = {}
    for _, slide, text in sorted(rows, key=lambda row: (row[1], _chunk_index(row[0]))):
        texts.setdefault(slide, []).append(text)
    return texts


def collection_name(course_id: int) -> str:
    return f"course_{course_id}"


def question_collection_name(course_id: int) -> str:
    return f"qcache_course_{course_id}"


class InMemoryStore:
    """Testler için: aynı arayüz, süreç belleğinde."""

    def __init__(self) -> None:
        self._items: dict[int, dict[str, tuple[Chunk, list[float]]]] = {}
        self._question_vectors = InMemoryQuestionVectors()

    def question_vectors(self) -> "InMemoryQuestionVectors":
        return self._question_vectors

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
        slide_number: int | None = None,
    ) -> list[ScoredChunk]:
        hits = [
            ScoredChunk(chunk, _cosine(vector, stored))
            for chunk, stored in self._items.get(course_id, {}).values()
            if chunk.metadata["document_id"] == document_id
            and chunk.metadata["document_version"] == document_version
            and (slide_number is None or chunk.slide_number == slide_number)
        ]
        hits.sort(key=lambda h: h.similarity, reverse=True)
        return hits[:k]

    def slide_texts(
        self,
        course_id: int,
        *,
        document_id: int,
        document_version: int,
        slide_numbers: list[int],
    ) -> dict[int, list[str]]:
        wanted = set(slide_numbers)
        return _group_by_slide(
            [
                (chunk.id, chunk.slide_number, chunk.text)
                for chunk, _ in self._items.get(course_id, {}).values()
                if chunk.metadata["document_id"] == document_id
                and chunk.metadata["document_version"] == document_version
                and chunk.slide_number in wanted
            ]
        )

    def delete(
        self,
        course_id: int,
        *,
        document_id: int,
        older_than: int | None = None,
        version: int | None = None,
    ) -> None:
        _check_delete_args(older_than, version)
        items = self._items.get(course_id, {})
        for chunk_id, (chunk, _) in list(items.items()):
            chunk_version = chunk.metadata["document_version"]
            if (
                chunk.metadata["document_id"] == document_id
                and (older_than is None or chunk_version < older_than)
                and (version is None or chunk_version == version)
            ):
                del items[chunk_id]


class InMemoryQuestionVectors:
    """Testler için soru vektörleri; iki thread'den güvenle çağrılır (yarış testleri)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # course_id → qa_id → (vektör, document_id, document_version, imza; alan yoksa None)
        self._items: dict[int, dict[int, tuple[list[float], int, int, str | None]]] = {}

    def upsert(
        self,
        course_id: int,
        qa_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        command_signature: str = "",
    ) -> None:
        signature = command_signature or None  # Chroma gibi: boş imza yazılmaz
        with self._lock:
            self._items.setdefault(course_id, {})[qa_id] = (
                vector,
                document_id,
                document_version,
                signature,
            )

    def query(
        self,
        course_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        k: int,
        command_signature: str | None = None,
    ) -> list[tuple[int, float]]:
        with self._lock:
            items = list(self._items.get(course_id, {}).items())
        hits = [
            (qa_id, _cosine(vector, stored))
            for qa_id, (stored, doc, version, signature) in items
            if doc == document_id
            and version == document_version
            and (command_signature is None or (signature or "") == command_signature)
        ]
        hits.sort(key=lambda h: h[1], reverse=True)
        return hits[:k]

    def delete(
        self,
        course_id: int,
        *,
        qa_id: int | None = None,
        document_id: int | None = None,
        older_than_version: int | None = None,
    ) -> None:
        _check_question_delete_args(qa_id, document_id, older_than_version)
        with self._lock:
            items = self._items.get(course_id, {})
            for key, (_, doc, version, _signature) in list(items.items()):
                if qa_id is not None:
                    matches = key == qa_id
                else:
                    matches = doc == document_id and (
                        older_than_version is None or version < older_than_version
                    )
                if matches:
                    del items[key]


def _cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0


class ChromaStore:
    """Chroma (kalıcı, `settings.chroma_path`). `chromadb` ilk kullanımda import edilir."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or get_settings().chroma_path
        self._client: Any = None
        self._question_vectors = ChromaQuestionVectors(self)

    def client(self) -> Any:
        """Paylaşılan `PersistentClient`; ilk kullanımda oluşturulur."""
        if self._client is None:
            import chromadb

            self._client = chromadb.PersistentClient(path=self.path)
        return self._client

    def _collection(self, course_id: int) -> Any:
        return self.client().get_or_create_collection(
            name=collection_name(course_id), metadata={"hnsw:space": "cosine"}
        )

    def question_vectors(self) -> "ChromaQuestionVectors":
        return self._question_vectors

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
        slide_number: int | None = None,
    ) -> list[ScoredChunk]:
        filters: list[dict[str, Any]] = [
            {"document_id": document_id},
            {"document_version": document_version},
        ]
        if slide_number is not None:
            filters.append({"slide_number": slide_number})
        result = self._collection(course_id).query(
            query_embeddings=[vector],
            n_results=k,
            where={"$and": filters},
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

    def slide_texts(
        self,
        course_id: int,
        *,
        document_id: int,
        document_version: int,
        slide_numbers: list[int],
    ) -> dict[int, list[str]]:
        if not slide_numbers:
            return {}
        result = self._collection(course_id).get(
            where={
                "$and": [
                    {"document_id": document_id},
                    {"document_version": document_version},
                    {"slide_number": {"$in": list(slide_numbers)}},
                ]
            },
            include=["documents", "metadatas"],
        )
        rows = zip(result["ids"], result["metadatas"], result["documents"], strict=True)
        return _group_by_slide([(i, int(meta["slide_number"]), text) for i, meta, text in rows])

    def delete(
        self,
        course_id: int,
        *,
        document_id: int,
        older_than: int | None = None,
        version: int | None = None,
    ) -> None:
        _check_delete_args(older_than, version)
        where: dict[str, Any] = {"document_id": document_id}
        if older_than is not None:
            where = {"$and": [where, {"document_version": {"$lt": older_than}}]}
        elif version is not None:
            # `query` ile aynı söz dizimi (eşitlik), Chroma 1.5.9'da denenmiş.
            where = {"$and": [where, {"document_version": version}]}
        self._collection(course_id).delete(where=where)


class ChromaQuestionVectors:
    """Soru vektörleri `qcache_course_<course_id>` koleksiyonunda; istemci `ChromaStore`'un."""

    def __init__(self, store: ChromaStore) -> None:
        self._store = store

    def _collection(self, course_id: int) -> Any:
        return self._store.client().get_or_create_collection(
            name=question_collection_name(course_id), metadata={"hnsw:space": "cosine"}
        )

    def upsert(
        self,
        course_id: int,
        qa_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        command_signature: str = "",
    ) -> None:
        metadata: dict[str, Any] = {
            "document_id": document_id,
            "document_version": document_version,
        }
        if command_signature:
            metadata[SIGNATURE_KEY] = command_signature
        self._collection(course_id).upsert(
            ids=[str(qa_id)], embeddings=[vector], metadatas=[metadata]
        )

    def query(
        self,
        course_id: int,
        vector: list[float],
        *,
        document_id: int,
        document_version: int,
        k: int,
        command_signature: str | None = None,
    ) -> list[tuple[int, float]]:
        filters: list[dict[str, Any]] = [
            {"document_id": document_id},
            {"document_version": document_version},
        ]
        if command_signature:
            filters.append({SIGNATURE_KEY: command_signature})
        if command_signature == "":
            # Alanı olmayan vektör sorgulanamaz: fazla aday alınır, imzalılar burada atılır.
            result = self._collection(course_id).query(
                query_embeddings=[vector],
                n_results=k * QUESTION_OVERFETCH,
                where={"$and": filters},
                include=["distances", "metadatas"],
            )
            rows = zip(
                result["ids"][0], result["distances"][0], result["metadatas"][0], strict=True
            )
            unsigned = [
                (int(qa_id), 1.0 - distance)
                for qa_id, distance, meta in rows
                if not (meta or {}).get(SIGNATURE_KEY)
            ]
            return unsigned[:k]
        result = self._collection(course_id).query(
            query_embeddings=[vector],
            n_results=k,
            where={"$and": filters},
            include=["distances"],
        )
        return [
            (int(qa_id), 1.0 - distance)
            for qa_id, distance in zip(result["ids"][0], result["distances"][0], strict=True)
        ]

    def delete(
        self,
        course_id: int,
        *,
        qa_id: int | None = None,
        document_id: int | None = None,
        older_than_version: int | None = None,
    ) -> None:
        _check_question_delete_args(qa_id, document_id, older_than_version)
        if qa_id is not None:
            self._collection(course_id).delete(ids=[str(qa_id)])
            return
        where: dict[str, Any] = {"document_id": document_id}
        if older_than_version is not None:
            where = {"$and": [where, {"document_version": {"$lt": older_than_version}}]}
        self._collection(course_id).delete(where=where)
