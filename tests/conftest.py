"""A complete app for tests: real PDFs, real in-memory Qdrant and real BM25. Only the model server is fake."""
import json
import math
import zlib

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import OpenAI
from qdrant_client import QdrantClient

from app import ingest, llm, main, retrieval
from app.config import settings
from app.fusion import tokenize


def make_pdf(pages: list[str], table: list[list[str]] | None = None) -> bytes:
    """Build a small valid PDF. The table, if given, is drawn with lines on the last page."""
    contents = [f"BT /F1 12 Tf 50 750 Td ({text}) Tj ET" for text in pages]
    if table:
        rows, columns = len(table), len(table[0])
        for r in range(rows + 1):
            contents[-1] += f"\n50 {700 - 20 * r} m {50 + 100 * columns} {700 - 20 * r} l S"
        for c in range(columns + 1):
            contents[-1] += f"\n{50 + 100 * c} 700 m {50 + 100 * c} {700 - 20 * rows} l S"
        for r, row in enumerate(table):
            for c, cell in enumerate(row):
                contents[-1] += f"\nBT /F1 10 Tf {55 + 100 * c} {686 - 20 * r} Td ({cell}) Tj ET"

    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, content in enumerate(contents):
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        )
        objects.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")

    pdf, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    pdf += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return pdf.encode("latin-1")


def fake_vector(text: str) -> list[float]:
    """Texts that share words get similar vectors. crc32 is stable, unlike Python's hash()."""
    vector = [0.0] * 256
    for word in tokenize(text):
        vector[zlib.crc32(word.encode()) % 256] += 1.0
    length = math.hypot(*vector) or 1.0
    return [value / length for value in vector]


class FakeModelServer:
    """Speaks the OpenAI API. Keeps the last chat request so tests can check the prompt."""

    answer = "It is 85 C [1]."

    def __init__(self) -> None:
        self.chat_request: dict = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if request.url.path.endswith("/embeddings"):
            data = [{"object": "embedding", "index": i, "embedding": fake_vector(t)} for i, t in enumerate(body["input"])]
            usage = {"prompt_tokens": 1, "total_tokens": 1}
            return httpx.Response(200, json={"object": "list", "model": "m", "data": data, "usage": usage})
        self.chat_request = body
        base = {"id": "1", "created": 1, "model": "m"}
        if not body.get("stream"):
            choice = {"index": 0, "message": {"role": "assistant", "content": self.answer}, "finish_reason": "stop"}
            return httpx.Response(200, json={**base, "object": "chat.completion", "choices": [choice]})
        parts = [
            {**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": word}}]}
            for word in self.answer.split(" ")
        ]
        parts.append({**base, "object": "chat.completion.chunk", "choices": []})
        text = "".join(f"data: {json.dumps(part)}\n\n" for part in parts) + "data: [DONE]\n\n"
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=text)


@pytest.fixture
def model(monkeypatch):
    server = FakeModelServer()
    http_client = httpx.Client(transport=httpx.MockTransport(server))
    client = OpenAI(base_url="http://model.test/v1", api_key="test", http_client=http_client)
    monkeypatch.setattr(llm, "get_client", lambda: client)
    return server


@pytest.fixture
def api(monkeypatch, tmp_path, model):
    """The API with an empty document folder at api.docs."""
    docs = tmp_path / "docs"
    docs.mkdir()
    qdrant = QdrantClient(":memory:")
    monkeypatch.setattr(ingest, "QdrantClient", lambda url: qdrant)
    monkeypatch.setattr(retrieval, "QdrantClient", lambda url: qdrant)
    monkeypatch.setattr(settings, "data_dir", str(docs))
    monkeypatch.setattr(settings, "chunks_path", str(tmp_path / "chunks.jsonl"))
    monkeypatch.setattr(settings, "use_bm25", True)
    monkeypatch.setattr(settings, "use_reranker", False)
    monkeypatch.setattr(settings, "extract_tables", True)
    monkeypatch.setattr(main, "_retriever", None)
    client = TestClient(main.app)
    client.docs = docs
    return client
