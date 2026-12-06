"""Slayt asistanı çekirdeği: indeksleme, getirme ve cevaplama (ADR-0005, ADR-0006 §1).

Üyelik kontrolü (FR-27) ve HTTP katmanı bu modülün çağıranlarındadır; bu fonksiyonlar
yetki kontrolü yapmaz. Embedder ve vektör deposu enjekte edilebilir; verilmezse gerçek
uygulamalar (`SentenceTransformerEmbedder`, `ChromaStore`) ilk kullanımda oluşturulur.
"""

from dataclasses import dataclass, field
from functools import lru_cache

from .chunking import chunk_pages
from .embedding import Embedder, SentenceTransformerEmbedder
from .pdf import ReaderFactory, pages
from .vector_store import ChromaStore, ScoredChunk, VectorStore

# Başlangıç değerleri; WBS-6.5 değerlendirme setinde ayarlanır.
SIMILARITY_THRESHOLD = 0.35  # kosinüs benzerliği; altı "not covered" (ADR-0005 §3)
TOP_K = 5


@lru_cache
def get_embedder() -> Embedder:
    return SentenceTransformerEmbedder()


@lru_cache
def get_vector_store() -> VectorStore:
    return ChromaStore()


@dataclass(frozen=True)
class Retrieval:
    """Bir sorunun açılan dokümandaki eşik üstü parçaları (en benzer önce)."""

    document_id: int
    document_version: int
    chunks: list[ScoredChunk] = field(default_factory=list)

    @property
    def is_not_covered(self) -> bool:
        return not self.chunks

    @property
    def slide_numbers(self) -> list[int]:
        return sorted({hit.chunk.slide_number for hit in self.chunks})


def index_document(
    pdf_bytes: bytes,
    *,
    course_id: int,
    deck_id: int,
    document_id: int,
    document_version: int,
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    reader_factory: ReaderFactory | None = None,
) -> int:
    """PDF'in bu sürümünü indeksler, ardından dokümanın eski sürümlerinin parçalarını siler.

    İndekslenen parça sayısını döner (0: PDF'te metin yok, ör. taranmış slayt).
    """
    embedder = embedder or get_embedder()
    store = store or get_vector_store()
    chunks = chunk_pages(
        pages(pdf_bytes, reader_factory=reader_factory),
        course_id=course_id,
        deck_id=deck_id,
        document_id=document_id,
        document_version=document_version,
    )
    if chunks:
        store.upsert(course_id, chunks, embedder.embed([c.text for c in chunks]))
    store.delete(course_id, document_id=document_id, keep_version=document_version)
    return len(chunks)


def delete_document_vectors(
    *, course_id: int, document_id: int, store: VectorStore | None = None
) -> None:
    """Kaldırılan dokümanın tüm sürümlerinin parçalarını siler (FR-22)."""
    (store or get_vector_store()).delete(course_id, document_id=document_id)


def retrieve(
    question: str,
    *,
    course_id: int,
    document_id: int,
    document_version: int,
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    top_k: int = TOP_K,
    threshold: float = SIMILARITY_THRESHOLD,
) -> Retrieval:
    """Yalnızca açılan dokümanın verilen sürümünde arar (FR-23); LLM çağırmaz."""
    embedder = embedder or get_embedder()
    store = store or get_vector_store()
    (vector,) = embedder.embed([question])
    hits = store.query(
        course_id, vector, document_id=document_id, document_version=document_version, k=top_k
    )
    return Retrieval(
        document_id=document_id,
        document_version=document_version,
        chunks=[hit for hit in hits if hit.similarity >= threshold],
    )
