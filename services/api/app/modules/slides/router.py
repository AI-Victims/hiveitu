"""T-06.1 uçları: ders dokümanları ve slayt asistanına soru (FR-22–FR-27, ADR-0005, ADR-0006).

İş mantığı `documents.py`'dedir. AI bağımlılıkları (`get_embedder`, `get_vector_store`,
`get_reader_factory`, `get_llm`) `Depends` ile gelir; testler bunları sahteleriyle değiştirir.
Uçlar `def`: indeksleme ve LLM çağrısı senkron, FastAPI bunları thread pool'da çalıştırır.
"""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status
from fastapi.routing import APIRoute
from pydantic import StringConstraints
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.llm import get_llm_service
from app.core.pagination import CursorParams, Page
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import documents
from .documents import MAX_DOCUMENT_BYTES, DocumentTooLargeError, Index, UploadedPdf
from .embedding import Embedder
from .models import TITLE_MAX
from .pdf import ReaderFactory
from .schemas import AnswerOut, CitationOut, DocumentOut, QuestionIn, QuestionOut
from .service import LLM, get_embedder, get_vector_store
from .vector_store import VectorStore

# Multipart zarfı ve form alanları için pay; dosyanın kendisi ayrıca tam sınırla kontrol edilir.
MAX_UPLOAD_BODY_BYTES = MAX_DOCUMENT_BYTES + 1024 * 1024

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX)]


class _UploadLimitRoute(APIRoute):
    """Content-Length sınırı aşan isteği gövde okunmadan 413 ile reddeder.

    FastAPI form gövdesini bağımlılıklardan önce okur (dosya diske yazılır); bu kontrol ondan
    önce çalışır. Content-Length'siz (chunked) istekler için dosya boyutu ayrıca kontrol edilir.
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def limited(request: Request) -> Response:
            length = request.headers.get("content-length", "")
            if length.isdigit() and int(length) > MAX_UPLOAD_BODY_BYTES:
                raise DocumentTooLargeError()
            return await handler(request)

        return limited


router = APIRouter(prefix="/slides", tags=["slides"], route_class=_UploadLimitRoute)


def get_reader_factory() -> ReaderFactory | None:
    """`None`: `pypdf` (gerçek okuyucu)."""
    return None


def get_llm() -> LLM:
    return get_llm_service()


def _index(
    embedder: Embedder = Depends(get_embedder),
    store: VectorStore = Depends(get_vector_store),
    reader_factory: ReaderFactory | None = Depends(get_reader_factory),
) -> Index:
    return Index(embedder=embedder, store=store, reader_factory=reader_factory)


def _read(file: UploadFile) -> UploadedPdf:
    # Sınırın bir bayt fazlası okunur: büyük dosya belleğe tamamen alınmadan 413 olur.
    return UploadedPdf(filename=file.filename or "", data=file.file.read(MAX_DOCUMENT_BYTES + 1))


@router.get(
    "/courses/{course_id}/documents",
    response_model=Page[DocumentOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Dersin dokümanları",
    description="Dersin topluluğu üyelerine, moderatörlerine ve yöneticilere açıktır (FR-27).",
)
def list_course_documents(
    course_id: int,
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[DocumentOut]:
    page = documents.list_documents(db, user.id, course_id, params)
    return Page[DocumentOut](
        items=[DocumentOut.model_validate(d) for d in page.items], next_cursor=page.next_cursor
    )


@router.post(
    "/courses/{course_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 404, 413, 422, 503),
    summary="Doküman ekle",
    description=(
        "Yalnızca dersin topluluk moderatörleri ve yöneticiler (FR-22). Yalnızca PDF, en fazla "
        "20 MB; paylaşım onayı zorunlu. Doküman yanıt dönmeden önce indekslenir."
    ),
)
def add_course_document(
    course_id: int,
    title: Annotated[Title, Form()],
    share_consent: Annotated[bool, Form(description="Paylaşım onayı; `true` olmalı.")],
    file: Annotated[UploadFile, File(description="PDF, en fazla 20 MB.")],
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    index: Index = Depends(_index),
) -> DocumentOut:
    document = documents.add_document(
        db,
        user.id,
        course_id,
        title=title,
        upload=_read(file),
        share_consent=share_consent,
        index=index,
    )
    return DocumentOut.model_validate(document)


@router.put(
    "/documents/{document_id}/file",
    response_model=DocumentOut,
    responses=error_responses(401, 403, 404, 413, 422, 503),
    summary="Dokümanı değiştir",
    description=(
        "Yeni PDF yeni bir sürüm olur (`document_version` + 1); sorular yeni sürümden "
        "cevaplanır. Başlık verilmezse korunur."
    ),
)
def replace_document_file(
    document_id: int,
    share_consent: Annotated[bool, Form(description="Paylaşım onayı; `true` olmalı.")],
    file: Annotated[UploadFile, File(description="PDF, en fazla 20 MB.")],
    title: Annotated[Title | None, Form()] = None,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    index: Index = Depends(_index),
) -> DocumentOut:
    document = documents.replace_document(
        db,
        user.id,
        document_id,
        upload=_read(file),
        share_consent=share_consent,
        title=title,
        index=index,
    )
    return DocumentOut.model_validate(document)


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 403, 404, 422),
    summary="Dokümanı kaldır",
    description="Kaldırılan doküman listelenmez ve slayt parçaları indeksten silinir (FR-22).",
)
def remove_document(
    document_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    store: VectorStore = Depends(get_vector_store),
) -> Response:
    documents.remove_document(db, user.id, document_id, store=store)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/documents/{document_id}/questions",
    response_model=Page[QuestionOut],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Dokümanın paylaşılan soruları",
    description=(
        "Dersin topluluğu üyelerine, moderatörlerine ve yöneticilere açıktır (FR-27). "
        "Güncel sürümün soruları en çok sorulan önce gelir; önceki sürümler "
        "`is_stale: true` ile onların ardından listelenir (FR-26). Kaldırılan cevabın "
        "metni gönderilmez (`answer_text: null`), `can_report: false` olur."
    ),
)
def list_document_questions(
    document_id: int,
    params: CursorParams = Depends(),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[QuestionOut]:
    page = documents.list_questions(db, user.id, document_id, params)
    return Page[QuestionOut](
        items=[
            QuestionOut(
                qa_id=row.qa_id,
                document_id=row.document_id,
                document_version=row.document_version,
                question_text=row.question_text,
                answer_text=None if row.is_removed else row.answer_text,
                page_refs=[] if row.is_removed else list(row.page_refs),
                is_not_covered=row.is_not_covered,
                is_removed=row.is_removed,
                is_stale=row.is_stale,
                answer_version=row.answer_version,
                ask_count=row.ask_count,
                can_report=not row.is_removed,
                created_at=row.created_at,
                last_asked_at=row.last_asked_at,
            )
            for row in page.items
        ],
        next_cursor=page.next_cursor,
    )


@router.post(
    "/documents/{document_id}/questions",
    response_model=AnswerOut,
    responses=error_responses(401, 403, 404, 422, 429, 503),
    summary="Dokümana soru sor",
    description=(
        "Cevap yalnızca açılan dokümanın güncel sürümünden gelir (FR-23); dokümanda yoksa "
        "yapay zekâ çağrılmadan `is_not_covered: true` döner. Günlük kullanıcı hakkı "
        "dolduysa 429 `AI_USER_LIMIT_REACHED` (`Retry-After`). Yapay zekâ servisi yoksa 503 "
        "`LLM_UNAVAILABLE`."
    ),
)
def ask_document_question(
    document_id: int,
    payload: QuestionIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    embedder: Embedder = Depends(get_embedder),
    store: VectorStore = Depends(get_vector_store),
    llm: LLM = Depends(get_llm),
) -> AnswerOut:
    result = documents.ask(
        db,
        user.id,
        document_id,
        payload.question,
        embedder=embedder,
        store=store,
        llm=llm,
        roles=user.roles,
    )
    return AnswerOut(
        document_id=result.document_id,
        document_version=result.document_version,
        answer_text=result.answer_text,
        page_refs=result.page_refs,
        citations=[
            CitationOut(slide_number=c.slide_number, quote=c.quote) for c in result.citations
        ],
        is_not_covered=result.is_not_covered,
        qa_id=result.qa_id,
        answer_version=result.answer_version,
    )
