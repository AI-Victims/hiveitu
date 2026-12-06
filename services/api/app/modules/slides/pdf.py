"""PDF slayt dosyasından sayfa metni çıkarma (ADR-0005, ADR-0006 §1.1).

`pypdf` (`[ai]` extra'sı) yalnızca gerçek okuyucu gerektiğinde import edilir; testler
`reader_factory` ile sahte okuyucu verir.
"""

import io
from collections.abc import Callable
from typing import Any

ReaderFactory = Callable[[io.BytesIO], Any]


def _pypdf_reader(stream: io.BytesIO) -> Any:
    from pypdf import PdfReader

    return PdfReader(stream)


def pages(
    pdf_bytes: bytes, *, reader_factory: ReaderFactory | None = None
) -> list[tuple[int, str]]:
    """PDF'in her sayfası için `(sayfa_no, metin)`; sayfa numarası 1'den başlar.

    Metni olmayan sayfa (ör. taranmış görsel) boş metinle döner; atlama kararı parçalamanındır.
    """
    reader = (reader_factory or _pypdf_reader)(io.BytesIO(pdf_bytes))
    return [
        (number, (page.extract_text() or "").strip())
        for number, page in enumerate(reader.pages, start=1)
    ]
