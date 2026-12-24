"""Dilekçenin PDF'i: imzalayan öğrencinin kendi nüshası (FR-16, UC-05 A3, #155, #499).

Tek sayfalık resmî dilekçe şablonu. Ders, imza tarihi, ad ve e-posta doludur; uygulamanın bilmediği
alanlar (fakülte, bölüm, sınıf, numara, dönem, gerekçe, telefon) noktalıdır, öğrenci çıktıyı
imzalarken elle yazar. Dilekçenin uygulamadaki başlığı ve metni basılmaz. Diğer imzalayanların
bilgisi bilerek yok; altbilgide yalnızca güncel sayıları yazar.
`fpdf2` ile üretilir (karar #174). Standart PDF fontlarında ğ, ş, ı ve İ olmadığı için
`fonts/` altındaki Noto Sans (OFL) gömülür; PDF'e yalnızca kullanılan harfler girer.
Metin düz yazılır (`markdown=False`): ders adındaki `<`, `&`, `**` biçimlendirme sayılmaz.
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

# Ders adından sonra gelen talep; dilekçe türüne göre değişir.
_REQUESTS = {
    "quota_increase": "dersinin kontenjanının artırılmasını;",
    "new_section": "dersine yeni şube açılmasını;",
    "unoffered_course": "dersinin açılmasını;",
}

_LINE = 9  # mm, noktalı yerlere elle yazılabilecek satır yüksekliği
_SIGNATURE_SPACE = 22  # mm, ıslak imza için boş alan


@dataclass(frozen=True)
class PetitionDocument:
    type: str
    course_code: str
    course_name: str
    title: str
    signer_name: str
    signer_email: str
    signed_at: datetime
    signature_count: int
    generated_at: datetime


def _local_date(value: datetime) -> str:
    """MySQL saat dilimsiz döndürür; değer UTC'dir."""
    aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value
    return aware.astimezone(_TSI).strftime("%d.%m.%Y")


class _PetitionPdf(FPDF):
    signature_count = 0

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font(_FONT, size=8)
        self.set_text_color(110)
        self.cell(
            0, 10, f"HiveITU · Bu dilekçeyi {self.signature_count} öğrenci imzaladı", align="C"
        )


def render_petition_pdf(doc: PetitionDocument) -> bytes:
    pdf = _PetitionPdf(format="A4")
    pdf.signature_count = doc.signature_count
    pdf.add_font(_FONT, "", FONT_DIR / "NotoSans-Regular.ttf")
    pdf.add_font(_FONT, "B", FONT_DIR / "NotoSans-Bold.ttf")
    pdf.set_title(doc.title)
    pdf.set_author(doc.signer_name)
    pdf.set_creator("HiveITU")
    pdf.set_creation_date(doc.generated_at)
    pdf.set_margins(20, 25, 20)
    pdf.set_auto_page_break(auto=True, margin=22)
    pdf.add_page()

    def paragraph(text: str, *, align: str = "L") -> None:
        pdf.multi_cell(0, _LINE, text, align=align, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def dots(width: float) -> str:
        return "." * int(width / pdf.get_string_width("."))

    pdf.set_font(_FONT, "B", 12)
    paragraph("İSTANBUL TEKNİK ÜNİVERSİTESİ", align="C")
    paragraph(f"{dots(60)} FAKÜLTESİ DEKANLIĞINA /", align="C")
    paragraph(f"{dots(60)} BAŞKANLIĞINA", align="C")
    pdf.ln(10)

    pdf.set_font(_FONT, "", 11)
    paragraph(
        f"Fakülteniz {dots(65)} Programı {dots(12)} sınıf, {dots(40)} numaralı öğrencisiyim. "
        f"{dots(45)} döneminde {doc.course_code} - {doc.course_name} {_REQUESTS[doc.type]}"
    )
    # Gerekçe her öğrencide farklıdır (mezuniyet, alttan ders, ÇAP): iki boş satır.
    for _ in range(2):
        paragraph(dots(pdf.epw - 3))
    paragraph("nedeniyle gereğini bilgilerinize saygılarımla arz ederim.")
    pdf.ln(12)

    paragraph(f"Tarih: {_local_date(doc.signed_at)}")
    paragraph(f"Adı Soyadı: {doc.signer_name}")
    paragraph("İmza:")
    pdf.ln(_SIGNATURE_SPACE)
    paragraph(f"Telefon: {dots(55)}")
    paragraph(f"E-posta: {doc.signer_email}")

    return bytes(pdf.output())
