"""Sayfaları parçalara bölme (chunking.chunk_pages)."""

from app.modules.slides.chunking import CHUNK_OVERLAP, CHUNK_SIZE, chunk_pages

IDS = {"course_id": 7, "deck_id": 3, "document_id": 11, "document_version": 2}


def test_short_page_is_one_chunk_with_full_metadata() -> None:
    chunks = chunk_pages([(4, "TCP üç yollu el sıkışması")], **IDS)

    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.text == "TCP üç yollu el sıkışması"
    assert chunk.metadata == {**IDS, "slide_number": 4}
    assert chunk.slide_number == 4


def test_page_of_exactly_chunk_size_is_not_split() -> None:
    chunks = chunk_pages([(1, "a" * CHUNK_SIZE)], **IDS)

    assert len(chunks) == 1


def test_long_page_is_split_into_overlapping_chunks_of_the_same_slide() -> None:
    text = "".join(chr(ord("a") + i % 26) for i in range(CHUNK_SIZE * 2))

    chunks = chunk_pages([(9, text)], **IDS)

    assert len(chunks) >= 2
    assert all(len(c.text) <= CHUNK_SIZE for c in chunks)
    assert all(c.slide_number == 9 for c in chunks)
    for left, right in zip(chunks, chunks[1:], strict=False):
        assert left.text[-CHUNK_OVERLAP:] == right.text[:CHUNK_OVERLAP]
    # parçalar birlikte sayfanın tamamını kapsar
    assert chunks[0].text.startswith(text[:50])
    assert chunks[-1].text.endswith(text[-50:])


def test_empty_pages_are_skipped() -> None:
    chunks = chunk_pages([(1, ""), (2, "   "), (3, "içerik")], **IDS)

    assert [c.slide_number for c in chunks] == [3]


def test_chunk_ids_are_unique_and_identify_document_version() -> None:
    text = "x" * (CHUNK_SIZE * 3)

    chunks = chunk_pages([(1, text), (2, "kısa")], **IDS)

    ids = [c.id for c in chunks]
    assert len(ids) == len(set(ids))
    assert all(i.startswith("11:2:") for i in ids)
    other_version = chunk_pages([(1, text)], **{**IDS, "document_version": 3})
    assert not set(ids) & {c.id for c in other_version}


def test_default_size_and_overlap() -> None:
    assert (CHUNK_SIZE, CHUNK_OVERLAP) == (800, 100)
