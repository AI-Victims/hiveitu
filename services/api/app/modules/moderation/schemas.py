"""Bildirme ve moderasyon kuyruğu istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from .models import NO_VERSION, REASON_MAX, ItemState, ItemType

INT_MAX = 2**31 - 1  # MySQL INT


def _as_utc(value: datetime) -> datetime:
    """MySQL DATETIME saat dilimsiz döner; değer UTC'dir. Yanıtta `Z` ile gösterilir."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# ADR-0008 §1. `notifications.schemas.UtcDatetime` ile aynı; modül sınırı yüzünden kopya.
UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


def _version_or_none(value: int | None) -> int | None:
    """`NO_VERSION` yalnızca veritabanındaki unique key içindir; yanıtta `null` döner."""
    return None if value == NO_VERSION else value


AnswerVersion = Annotated[
    int | None,
    BeforeValidator(_version_or_none),
    Field(
        description="Cevabın sürümü; cevap dışındaki türlerde `null`. "
        "`POST /reports`'a olduğu gibi gönderilebilir."
    ),
]


class QueueSort(StrEnum):
    """Kuyruk sıralaması; açık öğeler her zaman önce gelir (#422)."""

    NEWEST = "newest"
    REPORTS = "reports"
    AI_SCORE = "ai_score"


class QueueSource(StrEnum):
    """Öğenin kuyruğa nasıl girdiği; hem bildirilen hem işaretlenen öğe ikisine de uyar."""

    REPORTED = "reported"
    AI = "ai"


class ReportIn(BaseModel):
    item_type: ItemType
    item_id: int = Field(ge=1, le=INT_MAX, description="Cevapta `qa_id`.")
    answer_version: int | None = Field(
        default=None,
        ge=1,
        le=INT_MAX,
        description="Bildirilen cevabın sürümü: `answer` için zorunlu, diğer türlerde verilmez.",
    )
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=REASON_MAX)
    ] = Field(examples=["Hakaret içeriyor."])

    @model_validator(mode="after")
    def _version_only_for_answers(self) -> Self:
        if (self.item_type is ItemType.ANSWER) != (self.answer_version is not None):
            raise ValueError("answer_version yalnızca answer türünde ve zorunlu olarak verilir.")
        return self


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_type: ItemType
    item_id: int
    answer_version: AnswerVersion
    reason: str
    created_at: UtcDatetime


class PersonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class ContentAuthorOut(BaseModel):
    """İçeriğin sahibi (#422). `PersonOut`'tan ayrı: bildirenin e-postası hiç dönmez."""

    id: int
    full_name: str
    email: str | None = Field(description="Yalnızca isteyen admin ise dolu.")


class QueueReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reporter: PersonOut
    reason: str
    content_version: int = Field(description="Bildirilen metnin sürümü (`reported_texts`).")
    created_at: UtcDatetime


class ReportedTextOut(BaseModel):
    content_version: int
    text: str


class AiFlagOut(BaseModel):
    """AI'ın işaretlediği bir sürüm (§6.2)."""

    model_config = ConfigDict(from_attributes=True)

    content_version: int
    text: str = Field(description="İşaretlenen metin. Asistan cevapları AI kontrolüne girmez.")
    score: float = Field(description="0 uygun, 1 uygunsuz; eşikte ya da üstünde.")
    category: str = Field(
        description="`harassment`, `hate`, `sexual`, `spam`, `other` ya da `none`."
    )
    reason: str = Field(description="AI'ın kısa Türkçe gerekçesi.")
    flagged_at: UtcDatetime


class QueueItemOut(BaseModel):
    """Kuyruktaki öğe (ADR-0013 §6). Yalnızca topluluğun moderatörleri ve adminler görür."""

    id: int = Field(description="Kaldırma ve reddetme uçlarında kullanılan kimlik.")
    item_type: ItemType
    item_id: int
    answer_version: AnswerVersion
    community_id: int | None
    author: ContentAuthorOut | None = Field(
        description="İçeriğin sahibi. Asistan cevabında ve içerik bulunamazsa boş."
    )
    state: ItemState
    report_count: int = Field(
        description="Öğeyi yalnızca AI işaretlediyse ya da bir moderatör kuyruğa aldıysa 0."
    )
    new_report_count: int = Field(
        description="Son reddetmeden sonraki bildirimler; hiç reddedilmemiş öğede `report_count`."
    )
    last_reported_at: UtcDatetime = Field(
        description="Son bildirim; hiç bildirilmemiş öğede AI'ın işaretlediği ya da "
        "moderatörün kuyruğa aldığı an."
    )
    dismissed_at: UtcDatetime | None = Field(
        description="Son reddetme; öğe yeniden açılsa da kalır. Hiç reddedilmediyse ya da zamanı "
        "bilinmiyorsa boş."
    )
    reports: list[QueueReportOut] = Field(description="Eskiden yeniye.")
    reported_texts: list[ReportedTextOut] = Field(
        description="Bildirilen ya da AI'ın kontrol ettiği her farklı metin bir kez. "
        "Cevapta soru ve cevap birlikte."
    )
    current_text: str | None = Field(
        description="Öğe kaldırıldıysa ya da kaynağı (ör. cevabın dokümanı) silindiyse boş."
    )
    removed_by: PersonOut | None
    removed_at: UtcDatetime | None
    removed_text: str | None = Field(description="Kaldırılan metnin kopyası.")
    ai_score: float | None = Field(
        default=None,
        description="AI kontrolünün skoru: 0 uygun, 1 uygunsuz. Kontrol bitmediyse ya da "
        "yapılamadıysa ve asistan cevaplarında boş.",
    )
    ai_category: str | None = Field(
        default=None,
        description="`harassment`, `hate`, `sexual`, `spam`, `other` ya da `none`; "
        "`ai_score` boşsa boş.",
    )
    ai_reason: str | None = Field(
        default=None, description="AI'ın kısa Türkçe gerekçesi; `ai_score` boşsa boş."
    )
    ai_flags: list[AiFlagOut] = Field(
        description="AI'ın işaretlediği her sürüm, eskiden yeniye (§6.2). `ai_*` son kontrolü "
        "gösterir; bunlar öğe düzenlense ya da yeni kontrol yapılamasa da kalır.",
    )


class UncheckedItemOut(BaseModel):
    """AI'ın kontrol edemediği ve kuyrukta olmayan içerik (ADR-0013 §6.7)."""

    id: int = Field(description="Kontrolün kimliği; kuyruğa alma ucunda kullanılır.")
    item_type: ItemType
    item_id: int
    community_id: int | None
    author: ContentAuthorOut | None = Field(
        description="İçeriğin sahibi. Asistan cevabında ve içerik bulunamazsa boş."
    )
    current_text: str | None = Field(description="İçerik kaldırıldıysa ya da silindiyse boş.")
    check_started_at: UtcDatetime = Field(description="Son denemenin başladığı an.")
    invalid_answers: int = Field(
        description="AI'ın geçersiz yanıt sayısı. 5 olunca içerik yeniden denenmez; "
        "AI kesintileri sayılmaz."
    )
