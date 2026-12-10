"""Ders dokümanı tablosu (T-06.1, FR-22; ADR-0006 §1, §5).

Bir satır, bir dersin topluluğuna yüklenmiş bir PDF dokümanıdır; `document_version` her
değiştirmede artar. Kaldırılan doküman silinmez (`removed_at`): #41'in `DocumentQA` satırları
ve moderasyon kayıtları (ADR-0013) bu satıra bağlı kalır. PDF dosyasının kendisi saklanmaz;
yalnızca parçaları vektör deposundadır.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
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
