import json
import logging
import threading
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import rag
from .config import settings
from .ingest import ingest
from .retrieval import Retriever

app = FastAPI(title="Factory RAG Assistant", version="0.1.0")
_retriever: Retriever | None = None
_ingest_lock = threading.Lock()  # one ingestion at a time: it replaces the whole index
logger = logging.getLogger(__name__)


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        try:
            _retriever = Retriever()
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _retriever


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "provider": settings.llm_provider, "model": settings.chat_model}


@app.post("/ingest")
def run_ingest() -> dict:
    global _retriever
    if not _ingest_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="An ingestion is already running.")
    try:
        result = ingest()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _ingest_lock.release()
    _retriever = None  # rebuild the index on the next question
    return result


def pdf_files() -> dict[str, Path]:
    return {path.name: path for path in sorted(Path(settings.data_dir).glob("*.pdf"))}


@app.get("/documents")
def documents() -> dict:
    """List the PDFs with their number of indexed chunks (0 = not ingested yet)."""
    chunks: Counter[str] = Counter()
    index = Path(settings.chunks_path)
    if index.exists():
        lines = index.read_text(encoding="utf-8").splitlines()
        chunks.update(json.loads(line)["source"] for line in lines if line)
    return {
        "documents": [{"name": name, "chunks": chunks[name]} for name in pdf_files()],
        "ingesting": _ingest_lock.locked(),
    }


@app.get("/documents/{name}")
def document(name: str) -> FileResponse:
    # Look the name up in the list instead of building a path from it, so "../.env" cannot work.
    path = pdf_files().get(name)
    if path is None:
        raise HTTPException(status_code=404, detail="No such document.")
    return FileResponse(path, media_type="application/pdf", content_disposition_type="inline")


@app.post("/ask")
def ask(body: Question) -> dict:
    return rag.answer(body.question, get_retriever())


def sse(event: str, data: dict) -> str:
    """Format one Server-Sent Event. JSON keeps line breaks in the text from ending the event early."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/ask/stream")
def ask_stream(body: Question) -> StreamingResponse:
    retriever = get_retriever()  # before streaming starts, so a missing index still gives a normal 400

    def events() -> Iterator[str]:
        try:
            for event, data in rag.stream_answer(body.question, retriever):
                yield sse(event, data)
        except Exception:
            # Status 200 is already sent, so the error has to travel inside the stream.
            logger.exception("Streaming failed")
            yield sse("error", {"message": "The answer could not be completed."})

    # no-cache and X-Accel-Buffering stop proxies from holding the text back
    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)
