import re
from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from .models import BODY_MAX, COURSE_NAME_MAX, TITLE_MAX

PetitionTypeValue = Literal["quota_increase", "new_section", "unoffered_course"]

# Katalogdaki biçim (`courses` CSV içe aktarımıyla aynı kural): `blg101e` → `BLG 101E`.
_COURSE_CODE_RE = re.compile(r"^([A-ZÇĞİÖŞÜ]{2,4})\s*(\d{3})([A-Z]?)$")


def normalize_course_code(raw: str) -> str | None:
    match = _COURSE_CODE_RE.match(" ".join(raw.split()).upper())
    if match is None:
        return None
    prefix, number, suffix = match.groups()
    return f"{prefix} {number}{suffix}"


def _as_utc(value: datetime) -> datetime:
    """MySQL DATETIME saat dilimsiz döner; değer UTC'dir. Yanıtta `Z` ile gösterilir."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


REASON_MAX = 1000

TitleText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX)
]
BodyText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=BODY_MAX)
]


class _PetitionCourse(BaseModel):
    """Tür ve ders alanları: dilekçe ile taslağında (#154) aynı kurallar."""

    type: PetitionTypeValue = Field(
        description="`quota_increase` ve `new_section`: katalog dersi (`course_id`). "
        "`unoffered_course`: katalogda olmayan ders (`course_code` ve `course_name`)."
    )
    course_id: int | None = Field(default=None, description="Yalnızca katalog dilekçelerinde.")
    course_code: str | None = Field(
        default=None,
        description="Yalnızca açılmayan ders dilekçesinde; normalize edilir (`blg999e` → "
        "`BLG 999E`).",
        examples=["BLG 999E"],
    )
    course_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=COURSE_NAME_MAX)] | None
    ) = Field(default=None, description="Yalnızca açılmayan ders dilekçesinde.")

    @model_validator(mode="after")
    def _course_fields_match_the_type(self) -> Self:
        if self.type == "unoffered_course":
            if self.course_id is not None:
                raise ValueError("Açılmayan ders dilekçesinde course_id verilmez.")
            if not self.course_name:
                raise ValueError("Açılmayan ders dilekçesinde ders adı gerekli.")
            code = normalize_course_code(self.course_code or "")
            if code is None:
                raise ValueError("Ders kodu geçersiz (ör. BLG 999E).")
            self.course_code = code
        else:
            if self.course_id is None:
                raise ValueError("Katalog dilekçesinde course_id gerekli.")
            if self.course_code is not None or self.course_name is not None:
                raise ValueError("Katalog dilekçesinde ders kodu ve adı katalogdan gelir.")
        return self


class PetitionCreate(_PetitionCourse):
    title: TitleText = Field(examples=["BLG 999E açılsın"])
    body: BodyText = Field(description="Gerekçe ve dilekçe metni.")


class PetitionPdfLinkOut(BaseModel):
    path: str = Field(description="API kökenine göre yol; giriş başlığı olmadan tarayıcıda açılır.")
    token: str = Field(
        description="Yolun sonundaki anahtar; web görüntüleyicisi adresinde kullanır."
    )
    expires_at: datetime


class PetitionDraftIn(_PetitionCourse):
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=REASON_MAX)
    ] = Field(
        description="Talebin gerekçesi; taslak yalnızca bu bilgilerle yazılır.",
        examples=["Kontenjan ilk gün doldu; mezuniyet için bu ders gerekli."],
    )


class PetitionDraftOut(BaseModel):
    """Düzenlenebilir taslak; saklanmaz. Sınırlar `PetitionCreate` ile aynıdır."""

    title: TitleText
    body: BodyText


class PetitionUserOut(BaseModel):
    id: int
    full_name: str


class PetitionOut(BaseModel):
    """Dilekçe ve isteği yapan kullanıcının imzası."""

    id: int
    type: PetitionTypeValue
    course_id: int | None
    course_code: str = Field(description="Katalog dilekçesinde dersin kodu.")
    course_name: str = Field(description="Katalog dilekçesinde dersin adı.")
    title: str
    body: str
    creator: PetitionUserOut
    signature_count: int
    signature_threshold: int | None = Field(
        description="Açılmayan ders dilekçesinde topluluğun açılması için gereken imza sayısının "
        "güncel değeri. Katalog dilekçesinde ve eşik tanımlı değilse boş. Eşik sonradan "
        "değişebilir: topluluğun açıldığını `community_id` gösterir."
    )
    my_signature: bool = Field(description="İsteği yapan kullanıcı imzalamış mı.")
    community_id: int | None = Field(
        description="Açılmayan ders dilekçesi eşiğe ulaşınca açılan topluluk (FR-17)."
    )
    created_at: UtcDatetime
