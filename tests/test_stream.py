import json

import pytest
from fastapi.testclient import TestClient

from app import main, rag

CHUNK = {"source": "a.pdf", "page": 4, "text": "Max. 85 °C"}


class FakeRetriever:
    def __init__(self, chunks):
        self.chunks = chunks

    def search(self, question):
        return self.chunks


def ask(monkeypatch, chunks, chat_stream):
    monkeypatch.setattr(main, "_retriever", FakeRetriever(chunks))
    monkeypatch.setattr(rag, "chat_stream", chat_stream)
    response = TestClient(main.app).post("/ask/stream", json={"question": "Max. temperature?"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = []
    for block in response.text.strip().split("\n\n"):
        event, data = block.split("\n")  # fails if a line break in the text splits an event
        events.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


def test_sources_come_first_then_tokens_then_done(monkeypatch):
    events = ask(monkeypatch, [CHUNK], lambda messages: iter(["It is\n\n", "85 °C [1]"]))
    assert events == [
        ("sources", {"sources": [{"n": 1, "source": "a.pdf", "page": 4, "text": "Max. 85 °C"}]}),
        ("token", {"text": "It is\n\n"}),
        ("token", {"text": "85 °C [1]"}),
        ("done", {}),
    ]


def test_without_passages_the_model_is_not_called(monkeypatch):
    events = ask(monkeypatch, [], lambda messages: pytest.fail("model was called"))
    assert ("token", {"text": rag.NOT_FOUND}) in events


def test_error_during_streaming_is_reported_without_details(monkeypatch):
    def broken(messages):
        yield "It is"
        raise RuntimeError("secret internal detail")

    events = ask(monkeypatch, [CHUNK], broken)
    assert events[-1] == ("error", {"message": "The answer could not be completed."})
