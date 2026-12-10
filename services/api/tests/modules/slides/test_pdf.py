"""PDF'ten sayfa metni çıkarma (pdf.pages). pypdf gerekmez: okuyucu enjekte edilir."""

import io

import pytest

from app.modules.slides.pdf import PdfUnreadableError, pages


class _FakePage:
    def __init__(self, text: str | None) -> None:
        self._text = text

    def extract_text(self) -> str | None:
        return self._text


class _FakeReader:
    def __init__(self, texts: list[str | None]) -> None:
        self.pages = [_FakePage(t) for t in texts]


def test_pages_returns_one_based_page_numbers_and_text() -> None:
    received: list[bytes] = []

    def reader_factory(stream: io.BytesIO) -> _FakeReader:
        received.append(stream.read())
        return _FakeReader(["Giriş", "TCP el sıkışması"])

    result = pages(b"%PDF-fake", reader_factory=reader_factory)

    assert result == [(1, "Giriş"), (2, "TCP el sıkışması")]
    assert received == [b"%PDF-fake"]


def test_pages_turns_missing_text_into_empty_string() -> None:
    result = pages(b"x", reader_factory=lambda _: _FakeReader([None, "  metin  "]))

    assert result == [(1, ""), (2, "metin")]


def test_pages_uses_pypdf_by_default(monkeypatch) -> None:
    import sys
    import types

    fake_pypdf = types.ModuleType("pypdf")
    fake_pypdf.PdfReader = lambda stream: _FakeReader(["pypdf sayfası"])
    monkeypatch.setitem(sys.modules, "pypdf", fake_pypdf)

    assert pages(b"x") == [(1, "pypdf sayfası")]


# --- Okunamayan PDF (Yusuf'un #92 notu 2) ------------------------------------------------------
def _fake_pypdf(monkeypatch, reader_cls) -> None:
    import sys
    import types

    fake_pypdf = types.ModuleType("pypdf")
    fake_pypdf.PdfReader = reader_cls
    monkeypatch.setitem(sys.modules, "pypdf", fake_pypdf)


def test_reader_error_becomes_pdf_unreadable_error() -> None:
    def broken(_stream):
        raise ValueError("EOF marker not found")

    with pytest.raises(PdfUnreadableError):
        pages(b"%PDF-bozuk", reader_factory=broken)


def test_text_extraction_error_becomes_pdf_unreadable_error() -> None:
    class _BrokenPage:
        def extract_text(self):
            raise KeyError("/Contents")

    class _Reader:
        pages = [_BrokenPage()]

    with pytest.raises(PdfUnreadableError):
        pages(b"%PDF-x", reader_factory=lambda _: _Reader())


def test_encrypted_pdf_with_empty_password_is_decrypted(monkeypatch) -> None:
    class _Encrypted(_FakeReader):
        is_encrypted = True

        def __init__(self, _stream) -> None:
            super().__init__(["kısıtlı ama okunur"])
            self.passwords: list[str] = []

        def decrypt(self, password: str) -> int:
            self.passwords.append(password)
            return 1  # PasswordType.USER_PASSWORD

    _fake_pypdf(monkeypatch, _Encrypted)

    assert pages(b"%PDF-x") == [(1, "kısıtlı ama okunur")]


def test_encrypted_pdf_with_real_password_is_unreadable(monkeypatch) -> None:
    class _Locked(_FakeReader):
        is_encrypted = True

        def __init__(self, _stream) -> None:
            super().__init__(["gizli"])

        def decrypt(self, _password: str) -> int:
            return 0  # PasswordType.NOT_DECRYPTED

    _fake_pypdf(monkeypatch, _Locked)

    with pytest.raises(PdfUnreadableError):
        pages(b"%PDF-x")


def test_missing_pdf_library_is_not_reported_as_unreadable_pdf() -> None:
    # `pypdf` kurulu değilse sorun dosyada değil sunucuda: ImportError olduğu gibi yükselir.
    def no_pypdf(_stream):
        raise ImportError("No module named 'pypdf'")

    with pytest.raises(ImportError):
        pages(b"%PDF-1.7\nTCP", reader_factory=no_pypdf)
