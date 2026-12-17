"""T-06.1 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from .service import QUOTE_MAX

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


class CitationOut(BaseModel):
    """Cevabın dayandığı slayttan kısa alıntı (#140). Yalnızca getirilmiş parçadan kesilir."""

    slide_number: int = Field(examples=[2])
    quote: str = Field(
        max_length=QUOTE_MAX,
        description=(
            f"Slaydın metninden en fazla {QUOTE_MAX} karakter; uzunsa kelime sınırında kesilir "
            "ve `…` ile biter."
        ),
        examples=["TCP üç yollu el sıkışması kullanır"],
    )


class AnswerOut(BaseModel):
    """Açılan dokümanın güncel sürümünden cevap (FR-23)."""

    document_id: int
    document_version: int
    answer_text: str
    page_refs: list[int] = Field(description="Cevabın dayandığı slayt/sayfa numaraları.")
    citations: list[CitationOut] = Field(
        default_factory=list,
        description=(
            "`page_refs`'teki slaytlardan kısa alıntılar, aynı sırada. Not covered cevapta ve "
            "alıntı okunamadığında boştur."
        ),
    )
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


class QuestionOut(BaseModel):
    """Dokümanda paylaşılan bir soru ve cevabı (FR-25–FR-27, ADR-0006 §5).

    Güncel sürümün soruları en çok sorulan önce gelir; önceki sürümler `is_stale=true`
    ile onların ardından listelenir. Kaldırılan cevabın metni gönderilmez; istemci
    `is_removed` ile "moderatör tarafından kaldırıldı" gösterir.
    """

    qa_id: int = Field(description="Bildirimde `item_id` (`item_type: answer`).")
    document_id: int
    document_version: int = Field(description="Sorunun sorulduğu doküman sürümü.")
    question_text: str
    answer_text: str | None = Field(
        description="Kaldırılmış cevapta `null`; cevabın metni moderasyon kaydındadır."
    )
    page_refs: list[int] = Field(
        description="Cevabın dayandığı slayt/sayfa numaraları; kaldırılmış cevapta boş."
    )
    is_not_covered: bool
    is_removed: bool = Field(description="Moderatör cevabı kaldırdıysa `true`.")
    is_stale: bool = Field(
        description="Doküman değiştirildikten sonra kalan önceki sürüm sorusuysa `true`."
    )
    answer_version: int = Field(description="Bildirimde `answer_version`.")
    ask_count: int = Field(description="Sorunun kaç kez sorulduğu (FR-25).")
    can_report: bool = Field(description="Cevap bildirilebilir mi; kaldırılmışsa `false`.")
    created_at: UtcDatetime
    last_asked_at: UtcDatetime
