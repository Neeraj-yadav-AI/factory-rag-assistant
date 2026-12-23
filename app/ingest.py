"""Read PDFs, chunk them, embed the chunks and store them in Qdrant and a JSONL file for BM25."""
import json
import logging
from dataclasses import asdict
from pathlib import Path

from pypdf import PdfReader
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from .chunking import Chunk, make_chunks
from .config import settings
from .llm import embed
from .tables import load_tables

logger = logging.getLogger(__name__)
BATCH = 64


def load_pdf(path: Path) -> list[tuple[int, str]]:
    """Return (page number, text). pypdf reads the text; pdfplumber adds the table rows if it can.

    pdfplumber is not used for the text because it mixes up two-column pages and loses spaces.
    """
    reader = PdfReader(path)
    pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    if not settings.extract_tables:
        return pages
    try:
        tables = load_tables(path)
    except Exception:  # noqa: BLE001 - a file pdfplumber cannot open must not stop the ingestion
        logger.warning("pdfplumber could not read %s, using plain text only", path.name)
        return pages
    return [(number, f"{text}\n{tables[number]}" if number in tables else text) for number, text in pages]


def ingest(data_dir: str | None = None) -> dict:
    files = sorted(Path(data_dir or settings.data_dir).glob("*.pdf"))
    if not files:
        raise FileNotFoundError(f"No PDFs found in {data_dir or settings.data_dir}. See data/README.md.")

    chunks: list[Chunk] = []
    for path in files:
        chunks += make_chunks(load_pdf(path), path.name, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise ValueError("The PDFs contain no extractable text (scanned files need OCR first).")

    vectors: list[list[float]] = []
    for i in range(0, len(chunks), BATCH):
        vectors += embed([settings.embed_document_prefix + c.text for c in chunks[i : i + BATCH]])

    client = QdrantClient(url=settings.qdrant_url)
    if client.collection_exists(settings.collection):
        client.delete_collection(settings.collection)
    client.create_collection(
        settings.collection,
        vectors_config=VectorParams(size=len(vectors[0]), distance=Distance.COSINE),
    )
    points = [PointStruct(id=c.id, vector=v, payload=asdict(c)) for c, v in zip(chunks, vectors)]
    for i in range(0, len(points), BATCH):
        client.upsert(settings.collection, points=points[i : i + BATCH])

    out = Path(settings.chunks_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(asdict(c)) for c in chunks), encoding="utf-8")

    return {"files": len(files), "chunks": len(chunks)}


if __name__ == "__main__":
    print(ingest())
