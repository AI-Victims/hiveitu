"""T-02 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from pydantic import BaseModel, ConfigDict, Field

from .models import CRN_MAX


class TermOut(BaseModel):
    code: str = Field(examples=["2026-2027-bahar"])
    name: str = Field(examples=["2026–2027 Bahar"])


class CourseSummaryOut(BaseModel):
    """Katalog listesindeki ders (FR-06)."""

    id: int
    code: str = Field(examples=["BLG 101E"])
    name: str = Field(examples=["Bilgisayar Mühendisliğine Giriş"])
    instructors: list[str] = Field(description="Aktif şubelerin eğitmenleri, tekrarsız ve sıralı.")
    demand_count: int = Field(
        description="Dersi 'almak istiyorum' listesine ekleyen öğrenci sayısı."
    )


class SectionOut(BaseModel):
    crn: str = Field(examples=["21345"])
    instructor: str = Field(examples=["Ayşe Yılmaz"])


class InstructorPreferenceOut(BaseModel):
    """Eğitmen tercihi yalnızca sayaçtır: puan veya yorum yoktur (#91)."""

    instructor: str = Field(examples=["Ayşe Yılmaz"])
    count: int = Field(description="Bu eğitmenin bir şubesini tercih eden öğrenci sayısı.")


class DemandChoiceOut(BaseModel):
    """Öğrencinin bu dersteki seçimi; eğitmen seçmediyse iki alan da boştur."""

    crn: str | None
    instructor: str | None


class CourseDetailOut(BaseModel):
    id: int
    code: str
    name: str
    term: TermOut
    sections: list[SectionOut] = Field(description="Aktif şubeler, CRN sırasıyla.")
    demand_count: int = Field(description="Dersi listesine ekleyen öğrenci sayısı (FR-08).")
    instructor_preferences: list[InstructorPreferenceOut] = Field(
        description="Aktif şubelerin eğitmenleri ve tercih sayıları; eğitmen adına göre "
        "toplanır, Türkçe alfabe sırasıyla."
    )
    my_demand: DemandChoiceOut | None = Field(
        description="İsteği yapanın seçimi; ders listesinde değilse `null`."
    )


class DemandIn(BaseModel):
    """'Almak istiyorum' listesine ekleme veya eğitmen değiştirme (FR-07, UC-03 A1)."""

    model_config = ConfigDict(extra="forbid")

    crn: str | None = Field(
        default=None,
        min_length=1,
        max_length=CRN_MAX,
        description="Tercih edilen şubenin CRN'si; `null` ya da yoksa eğitmen seçilmez.",
        examples=["21345"],
    )


class MyDemandOut(BaseModel):
    """Öğrencinin listesindeki ders (#91)."""

    course_id: int
    code: str = Field(examples=["BLG 101E"])
    name: str
    is_active: bool = Field(description="Ders son yüklemede kaldırıldıysa `false`; talep korunur.")
    crn: str | None
    instructor: str | None
    demand_count: int


class SkippedRow(BaseModel):
    line: int = Field(description="Dosyadaki satır numarası (başlık 1. satırdır).")
    reason: str = Field(examples=["Geçersiz ders kodu: 'XYZ'."])


class CourseImportReport(BaseModel):
    """CSV yükleme raporu (FR-44). #34'teki yönetici ucu bunu olduğu gibi döner."""

    term_code: str
    courses_loaded: int = Field(description="Dosyadaki geçerli satırlardaki farklı ders sayısı.")
    sections_loaded: int = Field(description="Yüklenen (eklenen veya güncellenen) şube sayısı.")
    courses_deactivated: int = Field(
        description="Bu yüklemede dosyada olmadığı için pasifleşen ders."
    )
    sections_deactivated: int
    skipped_rows: list[SkippedRow]
