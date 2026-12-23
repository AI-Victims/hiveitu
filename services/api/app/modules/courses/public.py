"""`courses` modülünün diğer modüllere açık arayüzü (T-02).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #34 (admin): `import_course_csv` ve `set_current_term`; yönetici ucu yalnızca rolü kontrol
  eder ve dosyayı buraya verir (ADR-0011 §3.5). Rapor `CourseImportReport` olarak döner.
- #15, #16, #21: `get_course` ile dersin varlığı ve dönemi (dersler dönem bazlıdır).
- #159: `find_active_course_by_code` ile bir kodun güncel dönemde açılıp açılmadığı.
"""

from .csv_import import MAX_CSV_BYTES, REQUIRED_COLUMNS, CsvInvalidError
from .schemas import CourseImportReport, SkippedRow
from .service import (
    CourseRef,
    find_active_course_by_code,
    get_course,
    import_course_csv,
    set_current_term,
)

__all__ = [
    "MAX_CSV_BYTES",
    "REQUIRED_COLUMNS",
    "CourseImportReport",
    "CourseRef",
    "CsvInvalidError",
    "SkippedRow",
    "find_active_course_by_code",
    "get_course",
    "import_course_csv",
    "set_current_term",
]
