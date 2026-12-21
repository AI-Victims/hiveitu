"""`slides` modülünün diğer modüllere açık arayüzü (ADR-0005, ADR-0006).

Soru önbelleği (#41) bu fonksiyonları kullanır. Üyelik kontrolü (FR-27) çağıranın işidir.

    n = index_document(pdf_bytes, course_id=..., deck_id=..., document_id=..., document_version=...)
    retrieval = retrieve(question, course_id=..., document_id=..., document_version=...)
    result = answer(question, retrieval)   # LLMUnavailableError yükselebilir (NFR-09)
    delete_document_vectors(course_id=..., document_id=...)

`get_embedder()` süreç boyunca tek olan embedder'dır; `app/jobs.py` modeli açılışta bununla ısıtır
(#376).

`retrieval.slide_numbers` ADR-0006 §4.3'teki sayfa kontrolü için LLM çağırmadan kullanılabilir.

Moderasyon bildirilen cevabın metnini, sürümünü ve dersini `get_reportable_answers` ile okur
(ADR-0013 §5.4). Bu fonksiyon hiçbir şey yazmaz; dersin topluluğu yoksa onu bildirme oluşturur
(`communities.public.ensure_community_for_course`). Moderasyon bir asistan cevabını kendi
transaction'ında kaldırır (§6.4):

    removed = remove_answer(db, qa_id=..., answer_version=...)  # commit etmez
    # None: eski sürüm, zaten kaldırılmış ya da yok; yeniden üretilen cevaba dokunulmaz.
    # removed.question_text / answer_text: moderasyon kaydına yazılacak kopya.
    db.commit()  # moderasyon kaydıyla birlikte
    if removed is not None:
        delete_answer_vector(removed.course_id, removed.qa_id)  # commit'ten sonra; hata loglanır
"""

from .qcache import RemovedAnswer, ReportableAnswer, get_reportable_answers, remove_answer
from .service import (
    NOT_COVERED_ANSWER,
    AnswerResult,
    Retrieval,
    answer,
    delete_answer_vector,
    delete_document_vectors,
    get_embedder,
    index_document,
    retrieve,
)

__all__ = [
    "NOT_COVERED_ANSWER",
    "AnswerResult",
    "RemovedAnswer",
    "ReportableAnswer",
    "Retrieval",
    "answer",
    "delete_answer_vector",
    "delete_document_vectors",
    "get_embedder",
    "get_reportable_answers",
    "index_document",
    "remove_answer",
    "retrieve",
]
