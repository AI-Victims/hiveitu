"""Ders dokümanı iş mantığı: listeleme, ekleme, değiştirme, kaldırma, soru (#21, FR-22–FR-27).

Yetki: dokümanları görme ve soru sorma dersin topluluğunun üyelerine ve moderasyon
yetkisi olanlara (atanmış moderatör, admin) açıktır; ekleme, değiştirme ve kaldırma yalnızca
moderasyon yetkisi olanlara. Kontrol sırası: 404 (ders/doküman) → 403 → dosya.

İndeksleme senkrondur. MySQL ile Chroma arasında transaction yoktur (ADR-0006 §5):
- Ekleme/değiştirme: yeni sürüm vektörleri yazılır → MySQL commit → eski sürümler silinir.
  İndeksleme çökerse rollback yapılır (ekleme: satır yok; değiştirme: eski sürüm güncel kalır)
  ve yeni sürümün yarım vektörleri en iyi çabayla silinir.
- Kaldırma: MySQL commit → vektörler silinir. Silinemeyen vektör sürüm/doküman filtresi
  yüzünden sorgulara girmez; hata loglanır.

Soru önbelleği (#41, ADR-0006): soru önce saklanan cevaplarda aranır (`qcache.py`): exact, sonra
benzer (soru vektörleri `store.question_vectors()`'ta). Değiştirme eski sürüm satırlarını eskimiş
işaretler, kaldırma dokümanın satırlarını siler; ikisi de doküman satırıyla aynı transaction'dadır.
Soru vektörleri parçalar gibi MySQL commit'inden sonra yazılır ve silinir; hata loglanır (#144).

Soru komutları (#358, `commands.py`): `[slayt N]`, `[basit]`, `[ai]`, `[yeni]`. Komutlu soru
önbellekte komut imzasıyla saklanır (`qcache.keyed_norm`); `[yeni]` önbelleği hiç kullanmaz.
"""

import logging
from collections.abc import Callable, Collection
from dataclasses import dataclass

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, BadRequestError, ForbiddenError, NotFoundError
from app.core.llm import LLMResult, LLMUnavailableError, StopReason
from app.core.pagination import (
    CursorPage,
    CursorParams,
    decode_cursor,
    encode_cursor,
    paginate,
)
from app.modules.ai_usage.public import budget_exhausted, ensure_within_user_limit, record_usage
from app.modules.communities.public import can_moderate, is_member
from app.modules.courses.public import get_course
from app.modules.users.public import Role

from . import qcache
from .chunking import Chunk, chunk_pages
from .commands import parse_commands
from .embedding import Embedder
from .models import FILENAME_MAX, CourseDocument, DocumentQA, utcnow
from .normalize import normalize_question, question_hash
from .pdf import PdfUnreadableError, ReaderFactory, pages
from .service import (
    LLM,
    SLIDE_CHUNK_LIMIT,
    AnswerResult,
    Citation,
    Retrieval,
    answer,
    index_chunks,
    retrieve,
    slide_retrieval,
    stored_citations,
)
from .vector_store import QuestionCacheVectors, VectorStore

logger = logging.getLogger(__name__)

MAX_DOCUMENT_BYTES = 20 * 1024 * 1024  # FR-22
PDF_SIGNATURE = b"%PDF-"
# PDF imzası dosyanın ilk 1024 baytında herhangi bir yerde olabilir (ISO 32000-1 notu).
PDF_SIGNATURE_WINDOW = 1024


# ---------------------------------------------------------------------------
# Hatalar (F-02 zarfı; kodlar istemci sözleşmesidir)
# ---------------------------------------------------------------------------
class DocumentTooLargeError(AppError):
    status_code = 413
    default_code = "DOCUMENT_TOO_LARGE"
    default_message = "Doküman en fazla 20 MB olabilir."


class DocumentFileError(AppError):
    status_code = 422


class SlidesIndexUnavailableError(AppError):
    status_code = 503
    default_code = "SLIDES_INDEX_UNAVAILABLE"
    default_message = "Slayt asistanı şu anda kullanılamıyor. Lütfen daha sonra tekrar deneyin."


class SlideCommandInvalidError(AppError):
    """`[slayt N]` kullanılamıyor: slayt yok, metni yok ya da açıklanamayacak kadar uzun (#358).

    AI çağrılmaz, önbelleğe yazılmaz.
    """

    status_code = 422
    default_code = "SLIDE_COMMAND_INVALID"


class AnswerTooLongError(AppError):
    """AI cevabı `max_tokens`'a takıldı (#358, `stop_reason = MAX_TOKENS`). Cevap gösterilmez."""

    status_code = 422
    default_code = "ANSWER_TOO_LONG"
    default_message = "Cevap çok uzun olduğu için tamamlanamadı. Sorunuzu daraltın."

    def __init__(self, *, used_ai: bool) -> None:
        message = self.default_message
        if used_ai:
            message = message.removesuffix(".") + " ya da [ai] olmadan tekrar deneyin."
        super().__init__(message=message)


def _slide_missing(slide: int) -> SlideCommandInvalidError:
    return SlideCommandInvalidError(message=f"Bu dokümanda {slide}. slayt yok.")


def _slide_without_text() -> SlideCommandInvalidError:
    return SlideCommandInvalidError(message="Bu slaytta okunabilir metin yok.")


def _slide_too_long(slide: int) -> SlideCommandInvalidError:
    return SlideCommandInvalidError(
        message=(
            f"{slide}. slayt bu şekilde açıklanamayacak kadar uzun. Slayttaki belli bir konuyu "
            f"sorun, örneğin: [slayt {slide}] Garantörün sorumluluğu nedir?"
        )
    )


def _course_not_found() -> NotFoundError:
    return NotFoundError("COURSE_NOT_FOUND", "Ders bulunamadı.")


def _document_not_found() -> NotFoundError:
    return NotFoundError("DOCUMENT_NOT_FOUND", "Doküman bulunamadı.")


def _not_member() -> ForbiddenError:
    return ForbiddenError(
        "NOT_COMMUNITY_MEMBER", "Bu dersin dokümanları yalnızca topluluk üyelerine açıktır."
    )


def _not_moderator() -> ForbiddenError:
    return ForbiddenError(
        "NOT_COMMUNITY_MODERATOR",
        "Doküman eklemek, değiştirmek ve kaldırmak için topluluk moderatörü ya da yönetici "
        "olmalısınız.",
    )


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Index:
    """İndeksleme bağımlılıkları (router'da enjekte edilir, testlerde sahtedir)."""

    embedder: Embedder
    store: VectorStore
    reader_factory: ReaderFactory | None = None


@dataclass(frozen=True)
class UploadedPdf:
    filename: str
    data: bytes


@dataclass(frozen=True)
class _ParsedPdf:
    filename: str
    size_bytes: int
    pages: list[tuple[int, str]]


def _can_read(db: Session, user_id: int, course_id: int) -> bool:
    return is_member(db, user_id, course_id) or can_moderate(db, user_id, course_id)


def _active_document(db: Session, document_id: int, *, lock: bool = False) -> CourseDocument:
    stmt = select(CourseDocument).where(
        CourseDocument.id == document_id, CourseDocument.removed_at.is_(None)
    )
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    document = db.scalars(stmt).first()
    if document is None:
        raise _document_not_found()
    return document


def _parse(upload: UploadedPdf, *, share_consent: bool, index: Index) -> _ParsedPdf:
    """Onay, boyut, tür ve okunabilirlik (FR-22). DB'ye yazmadan önce çalışır."""
    if not share_consent:
        raise DocumentFileError(
            "SHARE_CONSENT_REQUIRED", "Dokümanı paylaşmak için paylaşım onayı vermelisiniz."
        )
    if len(upload.data) > MAX_DOCUMENT_BYTES:
        raise DocumentTooLargeError()
    if not upload.filename.lower().endswith(".pdf") or (
        PDF_SIGNATURE not in upload.data[:PDF_SIGNATURE_WINDOW]
    ):
        raise DocumentFileError("DOCUMENT_NOT_PDF", "Yalnızca PDF dosyası yüklenebilir.")
    try:
        page_texts = pages(upload.data, reader_factory=index.reader_factory)
    except PdfUnreadableError:
        raise DocumentFileError(
            "DOCUMENT_UNREADABLE",
            "PDF açılamadı. Dosya bozuk ya da parolayla korunuyor olabilir.",
        ) from None
    except ImportError as exc:
        # `pypdf` (`ai` extra'sı) kurulu değil: dosya geçerli olabilir, sorun sunucuda.
        logger.error("PDF okuyucu yüklenemedi (pypdf kurulu mu?)", exc_info=exc)
        raise SlidesIndexUnavailableError() from None
    if not any(text for _, text in page_texts):
        raise DocumentFileError(
            "DOCUMENT_NO_TEXT",
            "PDF'te okunabilir metin bulunamadı. Taranmış slaytlar desteklenmiyor.",
        )
    return _ParsedPdf(
        filename=upload.filename[:FILENAME_MAX], size_bytes=len(upload.data), pages=page_texts
    )


def _index_or_rollback(
    db: Session,
    chunks: list[Chunk],
    *,
    course_id: int,
    document_id: int,
    document_version: int,
    index: Index,
    cleanup: Callable[[], None],
) -> None:
    """Yeni sürümü eski sürümlere dokunmadan indeksler; çökerse rollback + temizlik + 503."""
    try:
        index_chunks(
            chunks,
            course_id=course_id,
            document_id=document_id,
            document_version=document_version,
            embedder=index.embedder,
            store=index.store,
            prune_older=False,
        )
    except Exception as exc:
        db.rollback()
        logger.error(
            "Doküman indekslenemedi: document_id=%s document_version=%s",
            document_id,
            document_version,
            exc_info=exc,
        )
        try:
            cleanup()
        except Exception as cleanup_exc:
            logger.warning(
                "Yarım indeksleme temizlenemedi: document_id=%s document_version=%s",
                document_id,
                document_version,
                exc_info=cleanup_exc,
            )
        raise SlidesIndexUnavailableError() from None


# ---------------------------------------------------------------------------
# İşlemler
# ---------------------------------------------------------------------------
def list_documents(
    db: Session, user_id: int, course_id: int, params: CursorParams
) -> CursorPage[CourseDocument]:
    if get_course(db, course_id) is None:
        raise _course_not_found()
    if not _can_read(db, user_id, course_id):
        raise _not_member()
    stmt = select(CourseDocument).where(
        CourseDocument.course_id == course_id, CourseDocument.removed_at.is_(None)
    )
    return paginate(db, stmt, params, order_by=(CourseDocument.created_at, CourseDocument.id))


def _question_cursor(cursor: str) -> tuple[bool, int, int]:
    """`(is_stale, -ask_count, -qa_id)` üçlüsü; bozuksa 400 `INVALID_CURSOR`."""
    values = decode_cursor(cursor, expected_len=3)
    if type(values[0]) is not bool or type(values[1]) is not int or type(values[2]) is not int:
        raise BadRequestError("INVALID_CURSOR", "Sayfa imleci geçersiz.")
    return values[0], values[1], values[2]


def list_questions(
    db: Session, user_id: int, document_id: int, params: CursorParams
) -> CursorPage[DocumentQA]:
    """Dokümanda paylaşılan sorular (FR-25–FR-27, ADR-0006 §5).

    Güncel sürüm önce, her bölümde en çok sorulan önce. Önceki sürümler `is_stale=true`
    ile güncel soruların ardından gelir; kaldırılan cevaplar da listede kalır (metni
    gönderilmez, istemci yer tutucu gösterir).
    """
    document = _active_document(db, document_id)
    if not _can_read(db, user_id, document.course_id):
        raise _not_member()

    stmt = select(DocumentQA).where(DocumentQA.document_id == document_id)
    if params.cursor is not None:
        is_stale, negative_ask_count, negative_qa_id = _question_cursor(params.cursor)
        stmt = stmt.where(
            tuple_(DocumentQA.is_stale, -DocumentQA.ask_count, -DocumentQA.qa_id)
            > tuple_(is_stale, negative_ask_count, negative_qa_id)
        )
    rows = list(
        db.scalars(
            stmt.order_by(
                DocumentQA.is_stale.asc(),
                DocumentQA.ask_count.desc(),
                DocumentQA.qa_id.desc(),
            ).limit(params.limit + 1)
        )
    )
    has_more = len(rows) > params.limit
    items = rows[: params.limit]
    next_cursor = None
    if has_more:
        last = items[-1]
        next_cursor = encode_cursor([last.is_stale, -last.ask_count, -last.qa_id])
    return CursorPage(items=items, next_cursor=next_cursor)


def add_document(
    db: Session,
    user_id: int,
    course_id: int,
    *,
    title: str,
    upload: UploadedPdf,
    share_consent: bool,
    index: Index,
) -> CourseDocument:
    if get_course(db, course_id) is None:
        raise _course_not_found()
    if not can_moderate(db, user_id, course_id):
        raise _not_moderator()
    parsed = _parse(upload, share_consent=share_consent, index=index)

    now = utcnow()
    document = CourseDocument(
        course_id=course_id,
        title=title,
        original_filename=parsed.filename,
        size_bytes=parsed.size_bytes,
        page_count=len(parsed.pages),
        chunk_count=0,
        document_version=1,
        share_consent_at=now,
        uploaded_by=user_id,
        updated_by=user_id,
        created_at=now,
        updated_at=now,
    )
    db.add(document)
    db.flush()
    document_id = document.id
    chunks = chunk_pages(
        parsed.pages,
        course_id=course_id,
        deck_id=document_id,  # bir PDF bir deste
        document_id=document_id,
        document_version=1,
    )
    document.chunk_count = len(chunks)
    _index_or_rollback(
        db,
        chunks,
        course_id=course_id,
        document_id=document_id,
        document_version=1,
        index=index,
        cleanup=lambda: index.store.delete(course_id, document_id=document_id),
    )
    db.commit()
    return document


def replace_document(
    db: Session,
    user_id: int,
    document_id: int,
    *,
    upload: UploadedPdf,
    share_consent: bool,
    title: str | None,
    index: Index,
) -> CourseDocument:
    """Yeni sürüm: `document_version + 1` (FR-22); sorular yeni sürümden cevaplanır (FR-26)."""
    course_id = _active_document(db, document_id).course_id
    if not can_moderate(db, user_id, course_id):
        raise _not_moderator()
    parsed = _parse(upload, share_consent=share_consent, index=index)

    # Eşzamanlı iki değiştirme sırayla sürüm alır; okumalar (soru, liste) kilitlenmez.
    document = _active_document(db, document_id, lock=True)
    version = document.document_version + 1
    chunks = chunk_pages(
        parsed.pages,
        course_id=course_id,
        deck_id=document_id,
        document_id=document_id,
        document_version=version,
    )

    def drop_new_version() -> None:
        index.store.delete(course_id, document_id=document_id, version=version)

    try:
        # Çöken bir önceki denemeden kalmış aynı numaralı sürüm parçaları yenisine karışmasın.
        drop_new_version()
    except Exception as exc:
        db.rollback()
        logger.error("Vektör deposuna erişilemedi: document_id=%s", document_id, exc_info=exc)
        raise SlidesIndexUnavailableError() from None
    _index_or_rollback(
        db,
        chunks,
        course_id=course_id,
        document_id=document_id,
        document_version=version,
        index=index,
        cleanup=drop_new_version,
    )

    now = utcnow()
    document.document_version = version
    document.original_filename = parsed.filename
    document.size_bytes = parsed.size_bytes
    document.page_count = len(parsed.pages)
    document.chunk_count = len(chunks)
    document.share_consent_at = now
    document.updated_by = user_id
    document.updated_at = now
    if title is not None:
        document.title = title
    # Eski sürümün cevapları bir daha kullanılmaz (FR-26). Commit'in hemen önünde: indeksleme
    # çökerse hiç çalışmaz, indeksleme sürerken de eski satırlar kilitlenmez (isabet beklemez).
    # Doküman FOR UPDATE ile tutulduğu için sürüm artışı ve is_stale aynı commit'te görünür.
    qcache.mark_stale(db, document_id=document_id, current_version=version)
    db.commit()

    try:
        index.store.delete(course_id, document_id=document_id, older_than=version)
    except Exception as exc:
        # Kalan eski sürüm parçaları sürüm filtresi yüzünden sorgulara girmez.
        logger.warning(
            "Dokümanın eski sürüm parçaları silinemedi: document_id=%s document_version=%s",
            document_id,
            version,
            exc_info=exc,
        )
    try:
        index.store.question_vectors().delete(
            course_id, document_id=document_id, older_than_version=version
        )
    except Exception as exc:
        # Kalanlar sürüm filtresi yüzünden sorgulara girmez (#144).
        logger.warning(
            "Dokümanın eski sürüm qcache vektörleri silinemedi: document_id=%s document_version=%s",
            document_id,
            version,
            exc_info=exc,
        )
    return document


def remove_document(db: Session, user_id: int, document_id: int, *, store: VectorStore) -> None:
    """Kaldırılan doküman listelenmez ve parçaları silinir (FR-22, ADR-0006 §5)."""
    document = _active_document(db, document_id)
    if not can_moderate(db, user_id, document.course_id):
        raise _not_moderator()
    course_id = document.course_id
    document.removed_at = utcnow()
    document.removed_by = user_id
    # Sıra soru yazımıyla aynı: önce doküman satırı, sonra önbellek satırları.
    db.flush()
    qcache.delete_for_document(db, document_id=document_id)
    db.commit()
    try:
        store.delete(course_id, document_id=document_id)
    except Exception as exc:
        logger.error(
            "Kaldırılan dokümanın vektörleri silinemedi: document_id=%s",
            document_id,
            exc_info=exc,
        )
    try:
        store.question_vectors().delete(course_id, document_id=document_id)
    except Exception as exc:
        logger.error(
            "Kaldırılan dokümanın qcache vektörleri silinemedi: document_id=%s",
            document_id,
            exc_info=exc,
        )


def ask(
    db: Session,
    user_id: int,
    document_id: int,
    question: str,
    *,
    embedder: Embedder,
    store: VectorStore,
    llm: LLM,
    roles: Collection[Role] = (),
) -> AnswerResult:
    """Açılan dokümanın güncel sürümünden cevap (FR-23–FR-25, ADR-0006 §4).

    Aynı sürümde aynı (normalize) soru daha önce cevaplandıysa saklanan cevap döner: LLM ve
    embedding kullanılmaz (NFR-09); vektör deposundan yalnızca alıntılar okunur (#140).
    Değilse soru bir kez embed edilir; aynı vektörle benzer sorular (qcache) ve slayt parçaları
    aranır. Sayfa kontrolünü geçen benzer soru varsa onun cevabı döner (LLM yok). Miss'te LLM
    açık transaction ve kilit olmadan çalışır; cevap ardından saklanır, soru vektörü
    commit'ten sonra yazılır. Normalize hâli boş
    soru (yalnızca noktalama) önbelleğe bakmadan cevaplanır; cevabı ve vektörü saklanmaz.

    Bu ayın AI bütçesi dolduysa (#216) saklı cevaplar ve "slaytlarda yok" cevabı yine döner;
    LLM gerektiren soru AI çalışmıyormuş gibi 503 alır. Bütçe kalmışsa kullanıcının günlük AI
    hakkına bakılır (#364, `roles` yönetici istisnası için): doluysa LLM gerektiren soru 429
    `AI_USER_LIMIT_REACHED` alır; saklı cevaplar ve "slaytlarda yok" cevabı yine döner.

    AI yanıtı tamamlanmadıysa (`stop_reason` END değil, #247) kullanım kaydı yazılır, cevap ve
    soru vektörü saklanmaz. Token sınırına takılan cevap 422 `ANSWER_TOO_LONG`, reddedilen ya da
    bilinmeyen sebeple biten cevap 503 `LLM_UNAVAILABLE` alır (#358).

    Komutlar (#358) üyelik kontrolünden sonra ayrıştırılır; geçersizse 422 ve AI çağrılmaz.
    - `[slayt N]`: slayt yoksa, metni yoksa ya da soru olmadan çok uzunsa 422
      `SLIDE_COMMAND_INVALID`. Soru yoksa slaytın bütün parçaları gönderilir (arama ve benzer
      eşleşme yok); soru varsa arama yalnızca o slaytta yapılır.
    - Önbellek anahtarı komut imzasını taşır; benzer eşleşme yalnızca aynı imzalılar arasındadır.
    - `[yeni]`: önbellekten okunmaz ve yazılmaz; `qa_id` boş döner. Kullanım kaydı yazılır.
    """
    document = _active_document(db, document_id)
    course_id = document.course_id
    version = document.document_version
    if not _can_read(db, user_id, course_id):
        raise _not_member()
    commands = parse_commands(question)  # InvalidQuestionCommandError → 422
    slide = commands.slide
    if slide is not None and not 1 <= slide <= document.page_count:
        raise _slide_missing(slide)
    signature = commands.signature
    query = commands.question  # komutları çıkarılmış soru; arama, embedding ve prompt bunu alır
    norm = normalize_question(query)
    key_norm = qcache.keyed_norm(signature, norm)
    key = question_hash(key_norm)
    # Yalnızca noktalama: hepsi aynı hash'e iner, önbelleğe alınmaz. Soru olmadan `[slayt N]`
    # boş normla da saklanır (anahtarı imzadır). `[yeni]` önbelleği hiç kullanmaz.
    use_cache = not commands.fresh and (norm != "" or commands.is_slide_task)

    if use_cache:
        cached = qcache.reuse_exact(
            db, document_id=document_id, document_version=version, question_hash=key
        )
        if cached is not None:
            db.commit()
            # #36 isabet sayımı için. Soru metni loglanmaz; AI kullanımı yok.
            logger.info("qcache hit kind=exact qa_id=%s", cached.qa_id)
            return _cached_result(cached, course_id=course_id, store=store)

    # Yavaş adımlar (embedding, aramalar, LLM) açık transaction ve kilit tutmadan çalışır.
    db.rollback()
    settings = get_settings()
    question_vectors = store.question_vectors()
    candidates: list[tuple[int, float]] = []
    vector: list[float] | None = None
    # Soru olmadan `[slayt N]` benzer aramaya girmez: soru metni ve vektörü yok.
    use_similar = use_cache and not commands.is_slide_task
    try:
        if slide is not None:
            parts = store.slide_texts(
                course_id, document_id=document_id, document_version=version, slide_numbers=[slide]
            ).get(slide, [])
        if commands.is_slide_task:
            retrieval = _whole_slide(parts, slide, document_id=document_id, version=version)
        else:
            if slide is not None and not parts:
                raise _slide_without_text()
            (vector,) = embedder.embed([query])
            if use_similar:
                candidates = _similar_candidates(
                    question_vectors,
                    vector,
                    course_id=course_id,
                    document_id=document_id,
                    document_version=version,
                    k=settings.qcache_top_k,
                    command_signature=signature,
                )
            retrieval = retrieve(
                query,
                course_id=course_id,
                document_id=document_id,
                document_version=version,
                store=store,
                vector=vector,
                slide_number=slide,
            )
    except SlideCommandInvalidError:
        raise
    except Exception as exc:
        logger.error("Slayt araması yapılamadı: document_id=%s", document_id, exc_info=exc)
        raise SlidesIndexUnavailableError() from None

    if use_similar:
        similar = qcache.reuse_similar(
            db,
            document_id=document_id,
            document_version=version,
            candidates=candidates,
            threshold=settings.qcache_similarity_threshold,
            slide_numbers=retrieval.slide_numbers,
            min_overlap=settings.qcache_min_page_overlap,
            command_signature=signature,
        )
        if similar is not None:
            db.commit()
            logger.info(
                "qcache hit kind=similar qa_id=%s similarity=%.4f",
                similar.answer.qa_id,
                similar.similarity,
            )
            return _cached_result(similar.answer, course_id=course_id, store=store)
        db.rollback()  # LLM çağrısı sırasında transaction açık kalmasın

    if not retrieval.is_not_covered:  # yalnızca LLM çağrılacaksa
        try:
            if budget_exhausted(db):
                logger.warning(
                    "Slayt sorusu AI'a gönderilmedi: aylık AI bütçesi doldu document_id=%s",
                    document_id,
                )
                raise LLMUnavailableError()
            ensure_within_user_limit(db, user_id, roles)  # AIUserLimitReachedError → 429
        finally:
            db.rollback()  # LLM çağrısı sırasında transaction açık kalmasın
    # LLMUnavailableError → 503 (NFR-09)
    result = answer(query, retrieval, llm=llm, commands=commands)
    if result.provider is not None:
        # NFR-12: her AI isteğinin kullanımı. Soru ve cevap metni loglanmaz.
        logger.info(
            "AI kullanımı: module=slides operation=answer document_id=%s document_version=%s "
            "provider=%s model=%s input_tokens=%d output_tokens=%d",
            result.document_id,
            result.document_version,
            result.provider,
            result.model,
            result.input_tokens,
            result.output_tokens,
        )
        # Kalıcı kayıt (#124). Hemen commit edilir: cevap aşağıda saklanamasa da AI isteği
        # yapılmıştır. Öncesinde açık iş yok (LLM'den önce `rollback`).
        record_usage(
            db,
            LLMResult(
                text="",  # metin kayda girmez
                provider=result.provider,
                model=result.model or "",
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
            ),
            module="slides",
            operation="answer",
            subject_type="document",
            subject_id=result.document_id,
            user_id=user_id,
        )
        db.commit()
    if result.stop_reason != StopReason.END:
        # #247: yarım ya da reddedilmiş cevap gösterilmez, önbelleğe ve vektör deposuna yazılmaz;
        # öğrenci tekrar sorabilir. Kullanım kaydı yukarıda yazıldı. Soru ve cevap metni loglanmaz.
        logger.warning(
            "Slayt cevabı kullanılmadı: AI yanıtı tamamlanmadı stop_reason=%s document_id=%s "
            "document_version=%s",
            result.stop_reason,
            result.document_id,
            result.document_version,
        )
        if result.stop_reason == StopReason.MAX_TOKENS:
            raise AnswerTooLongError(used_ai=commands.ai)  # #358
        raise LLMUnavailableError()
    if not use_cache or not result.cacheable:
        # `[yeni]` ya da AI bölümü ayrılamayan `[ai]` cevabı (#358): gösterilir; cevap ve soru
        # vektörü saklanmaz, paylaşılan sorulara girmez. Kullanım kaydı yukarıda yazıldı.
        return result
    stored = qcache.store_answer(
        db,
        document_id=document_id,
        document_version=version,
        question_text=question,
        question_norm=key_norm,
        question_hash=key,
        answer_text=result.answer_text,
        page_refs=result.page_refs,
        is_not_covered=result.is_not_covered,
    )
    if stored is None:
        db.rollback()
        raise _document_not_found()  # cevap üretilirken doküman kaldırıldı
    db.commit()
    if vector is not None:
        try:
            question_vectors.upsert(
                course_id,
                stored.qa_id,
                vector,
                document_id=document_id,
                document_version=stored.document_version,
                **({"command_signature": signature} if signature else {}),
            )
        except Exception as exc:
            # Cevap saklandı; yalnızca benzer eşleşmede bulunamaz (#144).
            logger.warning(
                "Sorunun qcache vektörü yazılamadı: document_id=%s qa_id=%s",
                document_id,
                stored.qa_id,
                exc_info=exc,
            )
    return _answer_result(stored, result.citations)


def _whole_slide(parts: list[str], slide: int, *, document_id: int, version: int) -> Retrieval:
    """Soru olmadan `[slayt N]`: metni yoksa ya da çok uzunsa 422, değilse slaytın tamamı."""
    if not parts:
        raise _slide_without_text()
    if len(parts) > SLIDE_CHUNK_LIMIT:
        raise _slide_too_long(slide)
    return slide_retrieval(
        parts, slide_number=slide, document_id=document_id, document_version=version
    )


def _similar_candidates(
    question_vectors: QuestionCacheVectors,
    vector: list[float],
    *,
    course_id: int,
    document_id: int,
    document_version: int,
    k: int,
    command_signature: str,
) -> list[tuple[int, float]]:
    """qcache adayları, yalnızca bu komut imzasıyla (#358); depo hata verirse benzer adım atlanır
    (miss'e devam)."""
    try:
        return question_vectors.query(
            course_id,
            vector,
            document_id=document_id,
            document_version=document_version,
            k=k,
            command_signature=command_signature,
        )
    except Exception as exc:
        logger.warning(
            "qcache sorgusu yapılamadı, benzer adım atlandı: document_id=%s",
            document_id,
            exc_info=exc,
        )
        return []


def _cached_result(
    cached: qcache.CachedAnswer, *, course_id: int, store: VectorStore
) -> AnswerResult:
    """Önbellekten dönen cevap; alıntılar depodan, satırın sürümünden okunur (#140)."""
    citations = stored_citations(
        course_id=course_id,
        document_id=cached.document_id,
        document_version=cached.document_version,
        page_refs=cached.page_refs,
        store=store,
    )
    return _answer_result(cached, citations)


def _answer_result(cached: qcache.CachedAnswer, citations: list[Citation]) -> AnswerResult:
    return AnswerResult(
        document_id=cached.document_id,
        document_version=cached.document_version,
        answer_text=cached.answer_text,
        page_refs=cached.page_refs,
        is_not_covered=cached.is_not_covered,
        citations=citations,
        qa_id=cached.qa_id,
        answer_version=cached.answer_version,
    )
