"""Sayfa metnini indekslenecek parçalara bölme (ADR-0006 §1.1).

Her sayfa (slayt) bir parçadır; `CHUNK_SIZE`'dan uzun sayfa `CHUNK_OVERLAP` kadar örtüşen
parçalara bölünür. Değerler WBS-6.5 değerlendirmesinde ayarlanır.
"""

from dataclasses import dataclass, field

CHUNK_SIZE = 500  # MiniLM-L12 ~128 token okur ≈ 500 Türkçe karakter
CHUNK_OVERLAP = 80


@dataclass(frozen=True)
class Chunk:
    """Vektör deposuna yazılan tek parça. `metadata` Chroma'ya olduğu gibi yazılır."""

    id: str
    text: str
    metadata: dict[str, int] = field(default_factory=dict)

    @property
    def slide_number(self) -> int:
        return self.metadata["slide_number"]


def _split(text: str, size: int, overlap: int) -> list[str]:
    if len(text) <= size:
        return [text]
    parts: list[str] = []
    start = 0
    while True:
        end = min(start + size, len(text))
        parts.append(text[start:end])
        if end == len(text):
            return parts
        start = end - overlap


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    course_id: int,
    deck_id: int,
    document_id: int,
    document_version: int,
) -> list[Chunk]:
    """`(sayfa_no, metin)` listesini parçalara böler; boş sayfalar atlanır."""
    chunks: list[Chunk] = []
    for slide_number, raw in pages:
        text = raw.strip()
        if not text:
            continue
        metadata = {
            "course_id": course_id,
            "deck_id": deck_id,
            "document_id": document_id,
            "document_version": document_version,
            "slide_number": slide_number,
        }
        for index, part in enumerate(_split(text, CHUNK_SIZE, CHUNK_OVERLAP)):
            chunk_id = f"{document_id}:{document_version}:{slide_number}:{index}"
            chunks.append(Chunk(id=chunk_id, text=part, metadata=dict(metadata)))
    return chunks
