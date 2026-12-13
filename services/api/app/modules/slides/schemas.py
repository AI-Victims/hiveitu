"""T-06.1 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

QUESTION_MAX = 1000


def _as_utc(value: datetime) -> datetime:
    """MySQL DATETIME saat dilimsiz döner; değer UTC'dir. Yanıtta `Z` ile gösterilir."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# ADR-0008 §1. `notifications.schemas.UtcDatetime` ile aynı; modül sınırı yüzünden kopya.
UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]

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
    created_at: UtcDatetime
    updated_at: UtcDatetime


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
    qa_id: int | None = Field(
        description=(
            "Cevabı bildirirken `item_id` (`POST /reports`, `item_type: answer`). Cevap "
            "saklanmadıysa (soru yalnızca noktalama) boştur ve bildirilemez."
        )
    )
    answer_version: int | None = Field(
        description="Cevabı bildirirken `answer_version`. `qa_id` ile birlikte dolu ya da boştur."
    )
