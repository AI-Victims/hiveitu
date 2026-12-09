"""T-06.1 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

QUESTION_MAX = 1000

QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=QUESTION_MAX)
]


class DocumentOut(BaseModel):
    """Dersin topluluğundaki bir PDF dokümanı (güncel sürümüyle)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    title: str = Field(examples=["Hafta 3: Taşıma Katmanı"])
    original_filename: str = Field(examples=["hafta3.pdf"])
    size_bytes: int
    page_count: int
    document_version: int = Field(description="Her değiştirmede 1 artar.")
    created_at: datetime
    updated_at: datetime


class QuestionIn(BaseModel):
    question: QuestionText = Field(examples=["TCP bağlantısı nasıl kurulur?"])


class AnswerOut(BaseModel):
    """Açılan dokümanın güncel sürümünden cevap (FR-23)."""

    document_id: int
    document_version: int
    answer_text: str
    page_refs: list[int] = Field(description="Cevabın dayandığı slayt/sayfa numaraları.")
    is_not_covered: bool = Field(
        description="Yanıt dokümanda yoksa `true`; bu durumda `page_refs` boştur."
    )
