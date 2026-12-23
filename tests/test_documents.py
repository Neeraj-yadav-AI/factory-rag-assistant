import json

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import settings


@pytest.fixture
def client(monkeypatch, tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "a.pdf").write_bytes(b"%PDF-1.4 a")
    (docs / "b.pdf").write_bytes(b"%PDF-1.4 b")
    (tmp_path / "secret.pdf").write_bytes(b"%PDF-1.4 secret")
    index = tmp_path / "chunks.jsonl"
    index.write_text("\n".join([json.dumps({"source": "a.pdf"})] * 3), encoding="utf-8")
    monkeypatch.setattr(settings, "data_dir", str(docs))
    monkeypatch.setattr(settings, "chunks_path", str(index))
    return TestClient(main.app)


def test_lists_documents_with_chunk_counts(client):
    assert client.get("/documents").json() == {
        "documents": [{"name": "a.pdf", "chunks": 3}, {"name": "b.pdf", "chunks": 0}],
        "ingesting": False,
    }


def test_serves_only_listed_documents(client):
    response = client.get("/documents/a.pdf")
    assert response.content == b"%PDF-1.4 a"
    assert response.headers["content-type"] == "application/pdf"
    assert client.get("/documents/missing.pdf").status_code == 404
    assert client.get("/documents/..%2Fsecret.pdf").status_code == 404
    assert client.get("/documents/..%5Csecret.pdf").status_code == 404


def test_second_ingestion_is_refused_while_one_runs(client, monkeypatch):
    def ingest_and_check():
        assert client.get("/documents").json()["ingesting"] is True
        assert client.post("/ingest").status_code == 409
        return {"files": 2, "chunks": 3}

    monkeypatch.setattr(main, "ingest", ingest_and_check)
    assert client.post("/ingest").json() == {"files": 2, "chunks": 3}
    assert client.get("/documents").json()["ingesting"] is False


def test_failed_ingestion_releases_the_lock(client, monkeypatch):
    def broken():
        raise ValueError("no text")

    monkeypatch.setattr(main, "ingest", broken)
    assert client.post("/ingest").status_code == 400
    assert client.post("/ingest").status_code == 400
