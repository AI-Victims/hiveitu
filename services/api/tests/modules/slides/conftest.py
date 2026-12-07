import pytest

from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.vector_store import InMemoryStore


class FakeReader:
    """pypdf.PdfReader yerine: `pages[i].extract_text()`."""

    def __init__(self, texts: list[str]) -> None:
        self.pages = [type("P", (), {"extract_text": lambda self, t=t: t})() for t in texts]


def _reader_for(*texts: str):
    return lambda _stream: FakeReader(list(texts))


@pytest.fixture
def reader_for():
    """`reader_for("sayfa 1", "sayfa 2")` → `pages(..., reader_factory=...)` için sahte okuyucu."""
    return _reader_for


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()
