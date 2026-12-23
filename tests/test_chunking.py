import pytest

from app.chunking import chunk_id, make_chunks, split_text


def test_short_text_is_one_chunk():
    assert split_text("hello world", size=100, overlap=10) == ["hello world"]


def test_chunks_respect_size_and_overlap():
    text = " ".join(f"word{i}" for i in range(500))
    pieces = split_text(text, size=200, overlap=50)
    assert len(pieces) > 1
    assert all(len(p) <= 200 for p in pieces)
    # consecutive chunks share some text
    assert pieces[0][-20:].split()[-1] in pieces[1]


def test_no_words_are_cut():
    text = " ".join(f"word{i}" for i in range(300))
    words = set(text.split())
    for piece in split_text(text, size=120, overlap=30):
        assert all(w in words for w in piece.split())


def test_whitespace_only_gives_no_chunks():
    assert split_text("   \n\t ", size=100, overlap=10) == []


def test_invalid_overlap_raises():
    with pytest.raises(ValueError):
        split_text("text", size=100, overlap=100)


def test_ids_are_stable_and_unique():
    assert chunk_id("a.pdf", 1, 0) == chunk_id("a.pdf", 1, 0)
    assert chunk_id("a.pdf", 1, 0) != chunk_id("a.pdf", 1, 1)


def test_make_chunks_keeps_source_and_page():
    chunks = make_chunks([(3, "some text on page three")], "doc.pdf", size=100, overlap=10)
    assert chunks[0].source == "doc.pdf"
    assert chunks[0].page == 3
