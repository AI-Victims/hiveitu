"""PDF'ten sayfa metni çıkarma (pdf.pages). pypdf gerekmez: okuyucu enjekte edilir."""

import io

from app.modules.slides.pdf import pages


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
