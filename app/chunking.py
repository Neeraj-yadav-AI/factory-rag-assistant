"""Split page text into overlapping chunks. No external dependencies, so it is easy to test."""
import hashlib
import uuid
from dataclasses import dataclass


@dataclass
class Chunk:
    id: str
    text: str
    source: str
    page: int


def split_text(text: str, size: int, overlap: int) -> list[str]:
    """Split text into pieces of about `size` characters, overlapping by `overlap`.

    Cuts at the last space before the limit so words are not broken.
    """
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("need size > 0 and 0 <= overlap < size")
    text = " ".join(text.split())
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", start, end)
            if cut > start + size // 2:
                end = cut
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= len(text):
            break
        next_start = max(end - overlap, start + 1)
        # Begin the next chunk at a word boundary, not in the middle of a word.
        if text[next_start - 1] != " ":
            space = text.find(" ", next_start, end)
            if space != -1:
                next_start = space + 1
        start = next_start
    return pieces


def chunk_id(source: str, page: int, index: int) -> str:
    """Stable id (a UUID, as Qdrant requires), so re-ingesting gives the same ids."""
    digest = hashlib.md5(f"{source}:{page}:{index}".encode()).hexdigest()
    return str(uuid.UUID(digest))


def make_chunks(pages: list[tuple[int, str]], source: str, size: int, overlap: int) -> list[Chunk]:
    chunks = []
    for page, text in pages:
        for i, piece in enumerate(split_text(text, size, overlap)):
            chunks.append(Chunk(chunk_id(source, page, i), piece, source, page))
    return chunks
