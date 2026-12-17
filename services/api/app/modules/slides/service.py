"""Slayt asistanı çekirdeği: indeksleme, getirme ve cevaplama (ADR-0005, ADR-0006 §1).

Üyelik kontrolü (FR-27) ve HTTP katmanı bu modülün çağıranlarındadır; bu fonksiyonlar
yetki kontrolü yapmaz. Embedder ve vektör deposu enjekte edilebilir; verilmezse gerçek
uygulamalar (`SentenceTransformerEmbedder`, `ChromaStore`) ilk kullanımda oluşturulur.
"""

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.llm import LLMResult, LLMSlots, StopReason, get_llm_service

from .chunking import Chunk, chunk_pages
from .embedding import Embedder, SentenceTransformerEmbedder
from .lexical import rank_by_keywords, reciprocal_rank_fusion
from .pdf import ReaderFactory, pages
from .vector_store import ChromaStore, ScoredChunk, VectorStore

logger = logging.getLogger(__name__)

# Başlangıç değerleri; WBS-6.5 değerlendirme setinde ayarlanır.
SIMILARITY_THRESHOLD = 0.35  # kosinüs benzerliği; altı "not covered" (ADR-0005 §3)
# #231: 37 kapsam içi soruda beklenen sayfa, yalnız vektörle K=5'te 29, karma aramayla K=10'da 34.
TOP_K = 10
# Karma arama dokümanın bütün parçalarını getirir (BM25'in IDF'i hepsinden hesaplanır). Parça
# sayısından büyük k ile Chroma 1.5.9 hatasız ve eksiksiz döner (8000 parçaya kadar denendi).
CANDIDATE_LIMIT = 5000

# Aynı anda AI'ı bekleyen soru sayısı (NFR-09, `LLMSlots`). Fazlası beklemez, 503 alır. Saklanan
# cevaplar ve eşik altı sorular AI çağırmaz, yer de harcamaz.
MAX_CONCURRENT_ANSWERS = 8
_answer_slots = LLMSlots("slides.answer", MAX_CONCURRENT_ANSWERS)

# Cevabın çıkış sınırı. Düşünme de `max_tokens`'a sayılır; varsayılan 1024 ile ölçüm öncesi denemede
# (#36) bir cevap 1017/1024 token kullandı. Sınıra takılan cevap gösterilmez (#247).
MAX_ANSWER_TOKENS = 4096

# #140: kaynak slayt alıntısının en fazla uzunluğu (karakter, `…` dahil).
QUOTE_MAX = 200

# ADR-0005 §3: eşik altında LLM çağrılmadan dönen sabit yanıt.
NOT_COVERED_ANSWER = "Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı."
PROMPT_PATH = Path(__file__).parent / "prompts" / "v1_answer.md"

_SLIDE_REF = re.compile(r"\[\s*slayt\s*#\s*(\d+)\s*\]", re.IGNORECASE)
# Metinden atılacak referans, önündeki boşlukla birlikte ("x [Slayt #9]." → "x.").
_SLIDE_REF_WITH_SPACE = re.compile(r"\s*" + _SLIDE_REF.pattern, re.IGNORECASE)
# Soru ve parça metni prompt'taki sınır etiketlerini kapatıp açamasın.
_DELIMITER_TAG = re.compile(r"</?\s*(?:soru|parca)\b[^>]*>", re.IGNORECASE)
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@lru_cache
def get_embedder() -> Embedder:
    return SentenceTransformerEmbedder()


@lru_cache
def get_vector_store() -> VectorStore:
    return ChromaStore()


@dataclass(frozen=True)
class Retrieval:
    """Bir sorunun açılan dokümandaki eşik üstü parçaları, karma arama sırasıyla (#231).

    `ScoredChunk.similarity` kosinüs benzerliğidir; sıra ona göre değil, vektör ve kelime
    sıralamalarının RRF birleşimine göredir.
    """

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
    prune_older: bool = True,
) -> int:
    """PDF'in bu sürümünü indeksler, ardından dokümanın daha eski sürümlerinin parçalarını siler.

    Daha yeni sürümlere dokunmaz: geç biten eski bir indeksleme yeni sürümü silmez. Arta kalan
    eski parçalar sürüm filtresi yüzünden sorgulara girmez, sonraki indekslemede silinir.
    `prune_older=False` eski sürümleri bırakır; çağıran onları DB commit'inden sonra siler.
    İndekslenen parça sayısını döner (0: PDF'te metin yok, ör. taranmış slayt).
    `PdfUnreadableError` (bozuk/şifreli PDF) çağırana yükselir.
    """
    chunks = chunk_pages(
        pages(pdf_bytes, reader_factory=reader_factory),
        course_id=course_id,
        deck_id=deck_id,
        document_id=document_id,
        document_version=document_version,
    )
    return index_chunks(
        chunks,
        course_id=course_id,
        document_id=document_id,
        document_version=document_version,
        embedder=embedder,
        store=store,
        prune_older=prune_older,
    )


def index_chunks(
    chunks: list[Chunk],
    *,
    course_id: int,
    document_id: int,
    document_version: int,
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    prune_older: bool = True,
) -> int:
    """Önceden parçalanmış bir sürümü indeksler (PDF'i bir kez okuyan upload ucu için)."""
    embedder = embedder or get_embedder()
    store = store or get_vector_store()
    if chunks:
        store.upsert(course_id, chunks, embedder.embed([c.text for c in chunks]))
    if prune_older:
        # Yalnızca daha eski sürümler silinir (`$lt`); yeni sürüm bu çağrıdan etkilenmez.
        store.delete(course_id, document_id=document_id, older_than=document_version)
    return len(chunks)


def delete_document_vectors(
    *, course_id: int, document_id: int, store: VectorStore | None = None
) -> None:
    """Kaldırılan dokümanın tüm sürümlerinin parçalarını siler (FR-22)."""
    (store or get_vector_store()).delete(course_id, document_id=document_id)


def delete_answer_vector(course_id: int, qa_id: int, *, store: VectorStore | None = None) -> None:
    """Moderatörün kaldırdığı cevabın soru vektörünü siler (ADR-0006 §5, ADR-0013 §6.4).

    `store` verilmezse varsayılan parça deposunun (`get_vector_store`) soru vektörleri kullanılır.

    Çağıran MySQL commit'inden sonra çağırır. Hata yükseltmez, loglanır: kalan vektör sorgulara
    girse bile satır `is_removed` olduğu için kullanılmaz (#144 tekrar deneme).
    """
    try:
        (store or get_vector_store()).question_vectors().delete(course_id, qa_id=qa_id)
    except Exception as exc:
        logger.error(
            "Kaldırılan cevabın qcache vektörü silinemedi: course_id=%s qa_id=%s",
            course_id,
            qa_id,
            exc_info=exc,
        )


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
    vector: list[float] | None = None,
) -> Retrieval:
    """Yalnızca açılan dokümanın verilen sürümünde arar (FR-23); LLM çağırmaz.

    Karma arama (#231): dokümanın bütün parçaları vektörle getirilir ve `threshold` altındakiler
    elenir; eşiği geçen parça yoksa sonuç "not covered"dır (ADR-0005 §3). Kalanlar BM25 ile de
    sıralanır (IDF bütün parçalardan, puanı 0 olan bu sıralamaya girmez), iki sıralama RRF ile
    birleştirilir ve ilk `top_k` parça döner. Eşitlikte vektör sırası belirler.

    `vector` verilirse soru yeniden embed edilmez (soru önbelleği aynı vektörü kullanır).
    """
    store = store or get_vector_store()
    if vector is None:
        (vector,) = (embedder or get_embedder()).embed([question])
    hits = store.query(
        course_id,
        vector,
        document_id=document_id,
        document_version=document_version,
        k=max(top_k, CANDIDATE_LIMIT),
    )
    by_vector = [i for i, hit in enumerate(hits) if hit.similarity >= threshold]
    if not by_vector:
        return Retrieval(document_id=document_id, document_version=document_version)
    by_keyword = rank_by_keywords(question, [hit.chunk.text for hit in hits], candidates=by_vector)
    order = reciprocal_rank_fusion([by_vector, by_keyword])
    return Retrieval(
        document_id=document_id,
        document_version=document_version,
        chunks=[hits[i] for i in order[:top_k]],
    )


# ---------------------------------------------------------------------------
# Kaynak alıntısı (#140)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Citation:
    """Cevabın dayandığı slayt ve o slaydın getirilmiş parçasından kısa bir alıntı."""

    slide_number: int
    quote: str


def make_quote(text: str, limit: int = QUOTE_MAX) -> str:
    """Boşlukları tekleştirir; `limit`'ten uzunsa kelime sınırında kesip `…` ekler."""
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    cut = flat[: limit - 1]
    if flat[limit - 1] != " ":
        # Kelimenin ortasındaysa önceki boşluğa dön; tek uzun kelimede sert kes.
        space = cut.rfind(" ")
        if space > 0:
            cut = cut[:space]
    return cut.rstrip() + "…"


def _citations(page_refs: list[int], chunks: Iterable[Chunk]) -> list[Citation]:
    """Her slayt için verilen sıradaki ilk parçasından alıntı; parçası yoksa alıntı yok."""
    first: dict[int, str] = {}
    for chunk in chunks:
        first.setdefault(chunk.slide_number, chunk.text)
    return [Citation(n, make_quote(first[n])) for n in page_refs if n in first]


def stored_citations(
    *,
    course_id: int,
    document_id: int,
    document_version: int,
    page_refs: list[int],
    store: VectorStore,
) -> list[Citation]:
    """Saklanan cevabın alıntıları, dokümanın bu sürümünün parçalarından (FR-23).

    Önbellekten dönen cevapta getirilmiş parça yoktur; slaydın ilk parçası okunur. Depo hata
    verirse boş liste döner ve hata loglanır: cevap alıntısız da gösterilebilir.
    """
    if not page_refs:
        return []
    try:
        texts = store.slide_texts(
            course_id,
            document_id=document_id,
            document_version=document_version,
            slide_numbers=page_refs,
        )
    except Exception as exc:
        logger.error(
            "Saklanan cevabın alıntıları okunamadı: document_id=%s document_version=%s",
            document_id,
            document_version,
            exc_info=exc,
        )
        return []
    return [Citation(n, make_quote(texts[n][0])) for n in page_refs if texts.get(n)]


# ---------------------------------------------------------------------------
# Cevaplama
# ---------------------------------------------------------------------------
class LLM(Protocol):
    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = ...
    ) -> LLMResult: ...


@dataclass(frozen=True)
class AnswerResult:
    """Cevap ve kullanım bilgisi. LLM çağrılmadıysa sağlayıcı alanları boştur (NFR-12)."""

    document_id: int
    document_version: int
    answer_text: str
    page_refs: list[int]
    is_not_covered: bool
    # #140: her `page_refs` slaytı için getirilmiş parçadan alıntı; not covered'da boş.
    citations: list[Citation] = field(default_factory=list)
    provider: str | None = None
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    # Saklanan cevabın kimliği (ADR-0013 §5.5); cevap saklanmadıysa boş.
    qa_id: int | None = None
    answer_version: int | None = None
    # LLM yanıtının nasıl bittiği (#247). END değilse cevap gösterilmez ve saklanmaz; kararı
    # kullanım kaydından sonra `documents.ask` verir. LLM çağrılmadıysa END.
    stop_reason: StopReason = StopReason.END


@lru_cache
def _prompt_sections() -> dict[str, str]:
    text = PROMPT_PATH.read_text(encoding="utf-8")
    parts = re.split(r"^# (system|user)\s*$", text, flags=re.MULTILINE)
    return {name: body.strip() for name, body in zip(parts[1::2], parts[2::2], strict=True)}


def _fill(template: str, **values: str) -> str:
    # Tek geçişte: değerlerin içindeki `{{...}}` yeniden işlenmez.
    return _PLACEHOLDER.sub(lambda m: values[m.group(1)], template)


def _as_data(text: str) -> str:
    return _DELIMITER_TAG.sub("", text).strip()


def build_prompt(question: str, retrieval: Retrieval) -> tuple[str, str]:
    """`(system, user)` mesajları (`prompts/v1_answer.md`)."""
    sections = _prompt_sections()
    chunks = "\n\n".join(
        f'<parca slayt="{hit.chunk.slide_number}">\n{_as_data(hit.chunk.text)}\n</parca>'
        for hit in retrieval.chunks
    )
    system = _fill(sections["system"], not_covered=NOT_COVERED_ANSWER)
    user = _fill(sections["user"], chunks=chunks, question=_as_data(question))
    return system, user


def _is_not_covered_reply(text: str) -> bool:
    return text.strip().strip("\"'“”").rstrip(".") == NOT_COVERED_ANSWER.rstrip(".")


def answer(question: str, retrieval: Retrieval, *, llm: LLM | None = None) -> AnswerResult:
    """Getirilen parçalardan cevap üretir (ADR-0005 §3–4, ADR-0006 §1.3–1.4).

    Eşik üstü parça yoksa LLM çağrılmaz. `page_refs`, cevaptaki `[Slayt #S]` referanslarından
    getirilen parçalara ait olanlardır; diğer referanslar cevap metninden de çıkarılır.
    `citations` her `page_refs` slaytının getirme sırasındaki ilk parçasından kesilir; LLM'den
    alıntı istenmez (#140).
    `LLMUnavailableError` çağırana olduğu gibi yükselir; `MAX_CONCURRENT_ANSWERS` soru zaten AI'ı
    bekliyorsa AI çağrılmadan da yükselir.
    """
    if retrieval.is_not_covered:
        return AnswerResult(
            document_id=retrieval.document_id,
            document_version=retrieval.document_version,
            answer_text=NOT_COVERED_ANSWER,
            page_refs=[],
            is_not_covered=True,
        )

    system, user = build_prompt(question, retrieval)
    with _answer_slots.slot():
        result = (llm or get_llm_service()).complete(
            user, system=system, max_tokens=MAX_ANSWER_TOKENS
        )
    usage = {
        "provider": result.provider,
        "model": result.model,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "stop_reason": result.stop_reason,
    }
    if _is_not_covered_reply(result.text):
        return AnswerResult(
            document_id=retrieval.document_id,
            document_version=retrieval.document_version,
            answer_text=NOT_COVERED_ANSWER,
            page_refs=[],
            is_not_covered=True,
            **usage,
        )

    retrieved = set(retrieval.slide_numbers)
    cited = {int(n) for n in _SLIDE_REF.findall(result.text)}
    text = _SLIDE_REF_WITH_SPACE.sub(
        lambda m: m.group(0) if int(m.group(1)) in retrieved else "", result.text
    )
    page_refs = sorted(cited & retrieved)
    if not page_refs:
        # Prompt her iddiaya referans istiyor; yoksa cevap slayta dayanmıyor olabilir.
        # Soru ve cevap metni loglanmaz.
        logger.warning(
            "Slayt cevabında geçerli [Slayt #S] referansı yok: document_id=%s document_version=%s",
            retrieval.document_id,
            retrieval.document_version,
        )
    return AnswerResult(
        document_id=retrieval.document_id,
        document_version=retrieval.document_version,
        answer_text=text.strip(),
        page_refs=page_refs,
        is_not_covered=False,
        citations=_citations(page_refs, (hit.chunk for hit in retrieval.chunks)),
        **usage,
    )
