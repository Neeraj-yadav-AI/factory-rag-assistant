"""The whole pipeline through the API: PDF -> index -> search -> prompt -> answer."""
import sys
from types import SimpleNamespace

import pytest
from conftest import make_pdf

from app import llm, rag
from app.config import settings
from app.main import get_retriever


@pytest.fixture
def ingested(api):
    sensor = make_pdf(["Sensor XR-200 overview.", "Maximum operating temperature is 85 C."])
    pump = make_pdf(["Pump maintenance."], table=[["Interval", "Action"], ["Weekly", "Check oil level"]])
    (api.docs / "sensor.pdf").write_bytes(sensor)
    (api.docs / "pump.pdf").write_bytes(pump)
    response = api.post("/ingest")
    assert response.status_code == 200
    assert response.json() == {"files": 2, "chunks": 3}
    return api


def ask(api, question):
    response = api.post("/ask", json={"question": question})
    assert response.status_code == 200
    return response.json()


def test_health(api):
    assert api.get("/health").json()["status"] == "ok"


def test_ask_before_ingest_explains_what_to_do(api):
    response = api.post("/ask", json={"question": "What is the limit?"})
    assert response.status_code == 400
    assert "/ingest" in response.json()["detail"]


def test_ingest_without_documents_is_a_clear_error(api):
    response = api.post("/ingest")
    assert response.status_code == 400
    assert "No PDFs found" in response.json()["detail"]


def test_ingest_of_scanned_pdf_mentions_ocr(api):
    (api.docs / "scan.pdf").write_bytes(make_pdf([""]))
    response = api.post("/ingest")
    assert response.status_code == 400
    assert "OCR" in response.json()["detail"]


@pytest.mark.parametrize("question", ["ab", "x" * 1001])
def test_question_length_is_checked(api, question):
    assert api.post("/ask", json={"question": question}).status_code == 422


def test_answer_cites_the_right_file_and_page(ingested, model):
    result = ask(ingested, "What is the maximum operating temperature?")
    assert result["answer"] == model.answer
    first = result["sources"][0]
    assert (first["n"], first["source"], first["page"]) == (1, "sensor.pdf", 2)
    prompt = model.chat_request["messages"][1]["content"]
    assert "[1] (sensor.pdf, page 2)\nMaximum operating temperature is 85 C." in prompt
    assert prompt.endswith("Question: What is the maximum operating temperature?")


def test_part_number_is_found(ingested):
    assert ask(ingested, "XR-200")["sources"][0]["source"] == "sensor.pdf"


def test_table_row_reaches_the_model_with_column_names(ingested, model):
    ask(ingested, "Which weekly action?")
    assert "Interval: Weekly; Action: Check oil level." in model.chat_request["messages"][1]["content"]


def test_vector_only_mode(ingested, monkeypatch):
    monkeypatch.setattr(settings, "use_bm25", False)
    assert ask(ingested, "maximum operating temperature")["sources"][0]["page"] == 2


def test_reranker_decides_the_final_order(ingested, monkeypatch):
    class FakeCrossEncoder:
        def __init__(self, name):
            pass

        def predict(self, pairs):
            return [1.0 if "Pump" in text else 0.0 for _, text in pairs]

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(CrossEncoder=FakeCrossEncoder))
    monkeypatch.setattr(settings, "use_reranker", True)
    assert ask(ingested, "maximum operating temperature")["sources"][0]["source"] == "pump.pdf"


def test_new_ingest_replaces_the_old_index(ingested):
    (ingested.docs / "sensor.pdf").unlink()
    assert ingested.post("/ingest").json()["files"] == 1
    sources = {source["source"] for source in ask(ingested, "maximum operating temperature")["sources"]}
    assert sources == {"pump.pdf"}


def test_stream_uses_the_model_and_ends_with_done(ingested):
    text = ingested.post("/ask/stream", json={"question": "maximum temperature"}).text
    assert text.index("event: sources") < text.index("event: token") < text.index("event: done")
    assert '{"text": "85"}' in text


def test_no_passages_means_no_model_call(ingested, monkeypatch, model):
    monkeypatch.setattr(get_retriever(), "search", lambda question: [])
    assert ask(ingested, "anything at all") == {"answer": rag.NOT_FOUND, "sources": []}
    assert model.chat_request == {}


@pytest.mark.parametrize(
    ("provider", "host"), [("ollama", "localhost"), ("openai", "api.openai.com")]
)
def test_provider_setting_selects_the_server(monkeypatch, provider, host):
    monkeypatch.setattr(settings, "llm_provider", provider)
    monkeypatch.setattr(settings, "openai_api_key", "test-key")
    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:11434/v1")
    llm.get_client.cache_clear()
    try:
        assert llm.get_client().base_url.host == host
    finally:
        llm.get_client.cache_clear()
