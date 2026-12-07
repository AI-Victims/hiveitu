"""T-02 istek/yanıt şemaları (API sözleşmesinin kaynağı)."""

from pydantic import BaseModel, Field


class TermOut(BaseModel):
    code: str = Field(examples=["2026-2027-bahar"])
    name: str = Field(examples=["2026–2027 Bahar"])


class CourseSummaryOut(BaseModel):
    """Katalog listesindeki ders (FR-06)."""

    id: int
    code: str = Field(examples=["BLG 101E"])
    name: str = Field(examples=["Bilgisayar Mühendisliğine Giriş"])
    instructors: list[str] = Field(description="Aktif şubelerin eğitmenleri, tekrarsız ve sıralı.")


class SectionOut(BaseModel):
    crn: str = Field(examples=["21345"])
    instructor: str = Field(examples=["Ayşe Yılmaz"])


class CourseDetailOut(BaseModel):
    id: int
    code: str
    name: str
    term: TermOut
    sections: list[SectionOut] = Field(description="Aktif şubeler, CRN sırasıyla.")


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
