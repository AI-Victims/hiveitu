"""Dönem ders listesi CSV'sini okur ve doğrular (FR-44, ADR-0011 §1–§2).

Yalnızca dosyayı çözer; veritabanına dokunmaz (yükleme: `service.import_course_csv`).

- Dosya seviyesi hatalar (bozuk kodlama, boş dosya, eksik sütun, büyük dosya) bütün dosyayı
  `422 CSV_INVALID` ile reddeder. `details.expected_columns` her zaman döner.
- Satır seviyesi hatalar satırı atlar; satır numarası ve Türkçe gerekçe raporlanır.
"""

import csv
import io
import re
from dataclasses import dataclass, field

from app.core.errors import AppError

from .models import COURSE_NAME_MAX, INSTRUCTOR_MAX
from .schemas import SkippedRow

REQUIRED_COLUMNS = ("course_code", "course_name", "crn", "instructor")
MAX_CSV_BYTES = 2 * 1024 * 1024

# İTÜ ders kodu: 2–4 harf, 3 rakam, isteğe bağlı tek harf (ör. "BLG 101E", "ITB 113").
_COURSE_CODE_RE = re.compile(r"^([A-ZÇĞİÖŞÜ]{2,4})\s*(\d{3})([A-Z]?)$")
_CRN_RE = re.compile(r"^\d{1,10}$")


class CsvInvalidError(AppError):
    status_code = 422
    default_code = "CSV_INVALID"
    default_message = "Ders listesi dosyası geçersiz."


@dataclass(frozen=True)
class CsvRow:
    line: int
    course_code: str
    course_name: str
    crn: str
    instructor: str


@dataclass
class ParsedCsv:
    rows: list[CsvRow] = field(default_factory=list)
    skipped: list[SkippedRow] = field(default_factory=list)


def _invalid(message: str, **details: object) -> CsvInvalidError:
    return CsvInvalidError(
        message=message, details={"expected_columns": list(REQUIRED_COLUMNS), **details}
    )


def normalize_course_code(raw: str) -> str | None:
    """`blg101e` → `BLG 101E`. Geçersizse `None`."""
    match = _COURSE_CODE_RE.match(" ".join(raw.split()).upper())
    if match is None:
        return None
    prefix, number, suffix = match.groups()
    return f"{prefix} {number}{suffix}"


def _decode(data: bytes) -> str:
    if len(data) > MAX_CSV_BYTES:
        raise _invalid("Dosya en fazla 2 MB olabilir.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _invalid(
            'Dosya UTF-8 değil. Tabloyu "CSV UTF-8" olarak kaydedip tekrar yükleyin.'
        ) from exc


def _delimiter(text: str) -> str:
    header = text.split("\n", 1)[0]
    return ";" if header.count(";") > header.count(",") else ","


def _column_indexes(header: list[str] | None) -> dict[str, int]:
    names = [name.strip().lower() for name in header or []]
    if not any(names):
        raise _invalid("Dosya boş.")
    indexes: dict[str, int] = {}
    for i, name in enumerate(names):
        indexes.setdefault(name, i)
    missing = [c for c in REQUIRED_COLUMNS if c not in indexes]
    if missing:
        raise _invalid(
            f"Dosyada gerekli sütunlar eksik: {', '.join(missing)}. "
            f"Beklenen sütunlar: {', '.join(REQUIRED_COLUMNS)}.",
            missing_columns=missing,
        )
    return indexes


def _row_error(values: dict[str, str], code: str | None) -> str | None:
    empty = [c for c in REQUIRED_COLUMNS if not values[c]]
    if empty:
        return f"Boş alan: {', '.join(empty)}."
    if code is None:
        return f"Geçersiz ders kodu: '{values['course_code']}'."
    if not _CRN_RE.match(values["crn"]):
        return f"Geçersiz CRN: '{values['crn']}'."
    if len(values["course_name"]) > COURSE_NAME_MAX:
        return f"Ders adı (course_name) en fazla {COURSE_NAME_MAX} karakter olabilir."
    if len(values["instructor"]) > INSTRUCTOR_MAX:
        return f"Eğitmen adı (instructor) en fazla {INSTRUCTOR_MAX} karakter olabilir."
    return None


def parse_course_csv(data: bytes) -> ParsedCsv:
    text = _decode(data)
    reader = csv.reader(io.StringIO(text), delimiter=_delimiter(text))
    parsed = ParsedCsv()
    crn_lines: dict[str, int] = {}
    try:
        indexes = _column_indexes(next(reader, None))
        for record in reader:
            if not any(cell.strip() for cell in record):
                continue  # boş satır
            values = {
                column: " ".join(record[i].split()) if i < len(record) else ""
                for column, i in indexes.items()
                if column in REQUIRED_COLUMNS
            }
            code = normalize_course_code(values["course_code"])
            error = _row_error(values, code)
            if error is None and values["crn"] in crn_lines:
                first = crn_lines[values["crn"]]
                error = f"CRN {values['crn']} dosyada daha önce geçti (satır {first})."
            if error is not None or code is None:
                reason = error or "Geçersiz satır."
                parsed.skipped.append(SkippedRow(line=reader.line_num, reason=reason))
                continue
            crn_lines[values["crn"]] = reader.line_num
            parsed.rows.append(
                CsvRow(
                    line=reader.line_num,
                    course_code=code,
                    course_name=values["course_name"],
                    crn=values["crn"],
                    instructor=values["instructor"],
                )
            )
    except csv.Error as exc:
        raise _invalid(f"Dosya CSV olarak okunamadı (satır {reader.line_num}).") from exc
    if not parsed.rows and not parsed.skipped:
        raise _invalid("Dosyada ders satırı yok.")
    return parsed
