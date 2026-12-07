"""T-02 (courses) testlerinin ortak verisi ve CSV üreticisi (ADR-0011 biçimi)."""

from collections.abc import Sequence

API = "/api/v1"
HEADER = ("course_code", "course_name", "crn", "instructor")
EXPECTED_COLUMNS = ["course_code", "course_name", "crn", "instructor"]
TERM_CODE = "2026-2027-bahar"
TERM_NAME = "2026–2027 Bahar"

# Üç ders, dört şube: BLG 101E'nin iki şubesi var.
CATALOG_ROWS: tuple[tuple[str, ...], ...] = (
    ("BLG 101E", "Bilgisayar Mühendisliğine Giriş", "21345", "Ayşe Yılmaz"),
    ("BLG 101E", "Bilgisayar Mühendisliğine Giriş", "21346", "Mehmet Öztürk"),
    ("MAT 103E", "Matematik I", "22001", "Zeynep Kaya"),
    ("FIZ 101E", "Fizik I", "23010", "Ali Demir"),
)


def make_csv(
    rows: Sequence[Sequence[str]],
    *,
    header: Sequence[str] = HEADER,
    delimiter: str = ",",
    encoding: str = "utf-8",
    bom: bool = False,
) -> bytes:
    lines = [delimiter.join(header), *(delimiter.join(row) for row in rows)]
    data = ("\r\n".join(lines) + "\r\n").encode(encoding)
    return (b"\xef\xbb\xbf" + data) if bom else data
