"""PDF slayt dosyasından sayfa metni çıkarma (ADR-0005, ADR-0006 §1.1).

`pypdf` (`[ai]` extra'sı) yalnızca gerçek okuyucu gerektiğinde import edilir; testler
`reader_factory` ile sahte okuyucu verir.
"""

import io
from collections.abc import Callable
from typing import Any

ReaderFactory = Callable[[io.BytesIO], Any]

# `pypdf.PasswordType.NOT_DECRYPTED`; pypdf import edilmeden karşılaştırılabilsin diye sayı.
_NOT_DECRYPTED = 0


class PdfUnreadableError(Exception):
    """PDF açılamadı: bozuk dosya ya da parolayla şifrelenmiş. Upload ucu 422'ye çevirir."""


def _pypdf_reader(stream: io.BytesIO) -> Any:
    from pypdf import PdfReader

    reader = PdfReader(stream)
    # Yalnızca izinleri kısıtlanmış PDF'ler boş kullanıcı parolasıyla açılır.
    if getattr(reader, "is_encrypted", False) and reader.decrypt("") == _NOT_DECRYPTED:
        raise PdfUnreadableError("Parolalı PDF")
    return reader


def pages(
    pdf_bytes: bytes, *, reader_factory: ReaderFactory | None = None
) -> list[tuple[int, str]]:
    """PDF'in her sayfası için `(sayfa_no, metin)`; sayfa numarası 1'den başlar.

    Metni olmayan sayfa (ör. taranmış görsel) boş metinle döner; atlama kararı parçalamanındır.
    Okuyucunun her hatası (bozuk yapı, şifre, sayfa içeriği) `PdfUnreadableError` olur.
    `ImportError` (`pypdf` kurulu değil) dosyanın değil sunucunun sorunudur; olduğu gibi yükselir.
    """
    try:
        reader = (reader_factory or _pypdf_reader)(io.BytesIO(pdf_bytes))
        return [
            (number, (page.extract_text() or "").strip())
            for number, page in enumerate(reader.pages, start=1)
        ]
    except (PdfUnreadableError, ImportError):
        raise
    except Exception as exc:  # pypdf'in hata türleri çok çeşitli (PdfReadError, KeyError...)
        raise PdfUnreadableError(type(exc).__name__) from exc
