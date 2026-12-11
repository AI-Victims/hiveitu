"""Dilekçenin PDF'i (FR-16, UC-05 A3, #155).

`fpdf2` ile üretilir (karar #174). Standart PDF fontlarında ğ, ş, ı ve İ olmadığı için
`fonts/` altındaki Noto Sans (OFL) gömülür; PDF'e yalnızca kullanılan harfler girer.
Metin düz yazılır (`markdown=False`): dilekçedeki `<`, `&`, `**` biçimlendirme sayılmaz.
Uzun metin kendiliğinden sonraki sayfaya geçer; her sayfanın altında "Sayfa i / N" yazar.
İmzalayanların adları bilerek yok: FR-16 yalnızca güncel imza sayısını ister.
Bu modül saf: veritabanına ve HTTP'ye dokunmaz, `PetitionDocument` alır, bayt döndürür.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

FONT_DIR = Path(__file__).parent / "fonts"
_FONT = "NotoSans"

# Türkiye 2016'dan beri yaz saatine geçmiyor: sabit UTC+3 yeter, imajda tzdata gerekmez.
_TSI = timezone(timedelta(hours=3))

TYPE_LABELS = {
    "quota_increase": "Kontenjan artırma",
    "new_section": "Yeni şube",
    "unoffered_course": "Açılmayan ders",
}

_LINE = 6  # mm, 11 punto metin için satır yüksekliği


@dataclass(frozen=True)
class PetitionDocument:
    id: int
    type: str
    course_code: str | None
    course_name: str | None
    title: str
    body: str
    creator_name: str
    signature_count: int
    created_at: datetime
    generated_at: datetime


def _tsi(value: datetime) -> str:
    """MySQL saat dilimsiz döndürür; değer UTC'dir."""
    aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value
    return aware.astimezone(_TSI).strftime("%d.%m.%Y %H:%M") + " (TSİ)"


class _PetitionPdf(FPDF):
    def footer(self) -> None:
        self.set_y(-15)
        self.set_font(_FONT, size=9)
        self.set_text_color(110)
        # `{nb}` toplam sayfa sayısıdır; fpdf2 çıktı sırasında doldurur.
        self.cell(0, 10, f"Sayfa {self.page_no()} / {{nb}}", align="C")


def render_petition_pdf(doc: PetitionDocument) -> bytes:
    pdf = _PetitionPdf(format="A4")
    pdf.add_font(_FONT, "", FONT_DIR / "NotoSans-Regular.ttf")
    pdf.add_font(_FONT, "B", FONT_DIR / "NotoSans-Bold.ttf")
    pdf.set_title(doc.title)
    pdf.set_author(doc.creator_name)
    pdf.set_creator("HiveITU")
    pdf.set_creation_date(doc.generated_at)
    pdf.set_margins(20, 20, 20)
    pdf.set_auto_page_break(auto=True, margin=22)
    pdf.add_page()

    def paragraph(
        text: str, *, size: float = 11, bold: bool = False, height: float = _LINE
    ) -> None:
        pdf.set_font(_FONT, "B" if bold else "", size)
        pdf.multi_cell(0, height, text, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_text_color(90)
    paragraph("HiveITU · Dilekçe", size=10)
    pdf.set_text_color(0)
    pdf.ln(2)
    paragraph(doc.title, size=15, bold=True, height=8)
    pdf.ln(2)

    course = " ".join(part for part in (doc.course_code, doc.course_name) if part)
    for label, value in (
        ("Tür", TYPE_LABELS.get(doc.type, doc.type)),
        ("Ders", course),
        ("Açan", doc.creator_name),
        ("Açılış", _tsi(doc.created_at)),
        # Sayı sonda da yazar; uzun dilekçede okuyan onu ilk sayfada görsün.
        ("İmza sayısı", str(doc.signature_count)),
    ):
        if value:
            paragraph(f"{label}: {value}", size=10)
    pdf.ln(4)

    paragraph(doc.body)
    pdf.ln(6)
    paragraph(f"İmza sayısı: {doc.signature_count}", bold=True)
    pdf.set_text_color(90)
    paragraph(f"Bu belge {_tsi(doc.generated_at)} tarihinde oluşturuldu.", size=9)

    return bytes(pdf.output())
