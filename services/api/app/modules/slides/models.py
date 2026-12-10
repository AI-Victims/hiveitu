"""Ders dokümanı ve soru önbelleği tabloları (T-06.1, #41; FR-22, FR-24–FR-26; ADR-0006).

`CourseDocument`: bir dersin topluluğuna yüklenmiş bir PDF dokümanı; `document_version` her
değiştirmede artar. Kaldırılan doküman silinmez (`removed_at`); moderasyon kayıtları (ADR-0013)
bu satıra bağlı kalabilir. Dokümanın `DocumentQA` satırları ise kaldırmada silinir (ADR-0006 §5).
PDF dosyasının kendisi saklanmaz; yalnızca parçaları vektör deposundadır.

`DocumentQA`: dokümanın bir sürümünde sorulan her farklı soru için bir satır (ADR-0006 §2).
"""

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import CHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

TITLE_MAX = 200
FILENAME_MAX = 255


def utcnow() -> datetime:
    """Saat dilimsiz UTC, saniyeye kesilmiş: MySQL DATETIME kesirli saniyeyi yuvarlar ve
    yazan yanıtla sonraki okuma aynı değeri göstermeli."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


class CourseDocument(Base):
    __tablename__ = "slides_documents"
    # Liste ucu: dersin kaldırılmamış dokümanları, en yeni önce (cursor: created_at, id).
    __table_args__ = (Index(None, "course_id", "removed_at", "created_at", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses_courses.id"))
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    original_filename: Mapped[str] = mapped_column(String(FILENAME_MAX))
    # Aşağıdaki üç alan güncel sürümün değerleridir.
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer)
    chunk_count: Mapped[int] = mapped_column(Integer)
    document_version: Mapped[int] = mapped_column(Integer, default=1)
    # Paylaşım onayı zorunlu (FR-22); her değiştirmede yeniden verilir.
    share_consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    removed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class DocumentQA(Base):
    """Saklanan soru ve cevabı (ADR-0006 §2, §5; uygulama notu (a)).

    Unique key (`document_id`, `document_version`, `question_hash`): aynı sürümde aynı
    normalize soru tek satırdır. Moderatörün kaldırdığı cevap yeni satır açmaz; aynı satır yeni
    cevapla güncellenir ve `answer_version` artar. Moderasyon kimliği (`qa_id`, `answer_version`)
    çiftidir (ADR-0013). Yazma yolu `qcache.py`'dedir.
    """

    __tablename__ = "slides_document_qa"
    __table_args__ = (UniqueConstraint("document_id", "document_version", "question_hash"),)

    qa_id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("slides_documents.id"))
    document_version: Mapped[int] = mapped_column(Integer)
    question_text: Mapped[str] = mapped_column(Text)
    question_norm: Mapped[str] = mapped_column(Text)
    # `question_norm`'un SHA-256'sı; ASCII: index kısa ve karşılaştırma bayt bayt.
    question_hash: Mapped[str] = mapped_column(CHAR(64, charset="ascii", collation="ascii_bin"))
    answer_text: Mapped[str] = mapped_column(Text)
    answer_version: Mapped[int] = mapped_column(Integer, default=1)
    page_refs: Mapped[list[int]] = mapped_column(JSON)
    is_not_covered: Mapped[bool] = mapped_column(Boolean)
    ask_count: Mapped[int] = mapped_column(Integer, default=1)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    is_removed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
