# Factory RAG Assistant

A question-answering assistant for manufacturing documentation. Engineers ask questions in plain language and get answers grounded in datasheets, manuals and work instructions, with citations that open the source passage.

It runs fully on-premise with a local LLM (Ollama), or with OpenAI, by changing one setting.

![Demo: a question about steam traps, the answer, and the source passage it cites](docs/demo.gif)

_Recorded on a laptop without a graphics card. The waiting time is shortened: the answer started after about 70 seconds._

## Why this project

Production and quality engineers spend a lot of time searching long PDFs for one specification, tolerance or procedure. This assistant:

- finds the right passage with **hybrid search** (keyword + semantic),
- answers **only from the documents** and cites the file and page,
- says so when the answer is not in the documents, instead of guessing,
- can run **without sending data to the cloud**, which matters for factory data.

## Architecture

```mermaid
flowchart LR
    subgraph Ingest
        A[PDF documents] --> B[pypdf: text<br/>pdfplumber: table rows]
        B --> C[Chunks of 800 characters]
        C --> D[(Qdrant: vectors)]
        C --> E[(BM25: keywords)]
    end
    subgraph Answer
        U[React chat UI] -->|question| F[Hybrid retrieval]
        F --> G[Reciprocal Rank Fusion]
        G --> H[Optional reranker]
        H --> I[Injection guard + prompt]
        I --> J[LLM: Ollama or OpenAI]
        J -->|streamed answer with citations| U
    end
    D --> F
    E --> F
```

## Features

| Feature | How |
|---|---|
| Hybrid search | Dense vectors in Qdrant + BM25, merged with Reciprocal Rank Fusion |
| Reranking | Optional cross-encoder (`USE_RERANKER=true`) |
| Grounded answers | Prompt restricts the model to the retrieved context and requires `[n]` citations |
| Local or cloud LLM | Same code for Ollama and OpenAI through the OpenAI-compatible API |
| Evaluation | Retrieval hit rate and MRR, by page and by passage, on a labelled question set (`eval/`) |
| Chat UI | React + TypeScript: streamed answers, citations that open the source passage and the PDF page, document list, ingest button |
| Streaming | `/ask/stream` sends the sources first, then the answer piece by piece (Server-Sent Events) |
| Table-aware parsing | pdfplumber adds each table row with its column names; pypdf reads the text and is the fallback |
| Prompt-injection guard | Removes instruction-like sentences from document text; a basic layer, not complete protection |
| Tracing | Optional, with Langfuse (`LANGFUSE_ENABLED=true`) |
| API | FastAPI with `/ingest`, `/ask`, `/ask/stream`, `/documents` and `/health` |
| Deployment | Docker Compose (frontend + API + Qdrant), [guide for a cloud VM](docs/DEPLOYMENT.md) |
| Tests and CI | 64 Python tests (97% coverage of `app/`), frontend tests, ruff and build on GitHub Actions |

## Tech stack

Python 3.12 · FastAPI · React · TypeScript · Vite · Qdrant · rank-bm25 · Ollama / OpenAI · pypdf · pdfplumber · sentence-transformers (optional) · Docker · pytest · GitHub Actions

## Quick start

**1. Get a local model running (or use OpenAI instead, see step 2)**

```bash
# Install Ollama from https://ollama.com, then:
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

**2. Configure**

```bash
cp .env.example .env
# For OpenAI: set LLM_PROVIDER=openai, OPENAI_API_KEY, CHAT_MODEL and EMBED_MODEL
```

**3. Add documents**

```bash
python scripts/download_docs.py
```

This downloads the public PDFs listed in [data/SOURCES.md](data/SOURCES.md) into `data/docs/`. You can also add your own, see [data/README.md](data/README.md).

**4. Run**

```bash
docker compose up --build     # chat UI on http://localhost:8080, API on http://localhost:8000
```

Or run the API and the frontend locally for development:

```bash
docker compose up -d qdrant
pip install -r requirements.txt
uvicorn app.main:app --reload
# in a second terminal (needs Node.js 22.12 or newer):
cd frontend && npm install && npm run dev     # http://localhost:5173
```

**5. Ingest and ask**

Use the chat UI, or the API directly:

```bash
curl -X POST localhost:8000/ingest
curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
     -d '{"question": "What is the maximum operating temperature?"}'
```

Example response:

```json
{
  "answer": "The maximum operating temperature is 85 °C [1].",
  "sources": [{"n": 1, "source": "sensor_datasheet.pdf", "page": 4, "text": "Operating temperature: -20 to 85 °C ..."}]
}
```

For a streamed answer, use `/ask/stream` with `curl -N` and the same body.

Interactive API docs: http://localhost:8000/docs

## Evaluation

Retrieval quality is measured on 25 labelled questions in `eval/questions.jsonl`: 8 with part numbers or component names, 10 about exact values and 7 in everyday wording. Each question names the file, the pages that contain the answer, and a short phrase that the right passage must contain. The index holds 19 public PDFs (553 pages).

```bash
python -m eval.run_eval --mode vector    # or hybrid, rerank
```

Hit rate @5 is the share of questions with a correct result in the top 5. MRR is higher when that result is nearer the top. A result can be counted in two ways:

- **By page:** the passage comes from a correct page.
- **By passage:** the passage also contains the answer. This is stricter, and it is what the model needs.

**By passage, default index (800 characters + table rows)**

| Setup | Hit rate @5 by page | Hit rate @5 by passage | MRR by passage |
|---|---|---|---|
| Vector search only | 0.92 | 0.72 | 0.591 |
| Hybrid (vector + BM25), used in the app | 0.92 | 0.84 | 0.597 |
| Hybrid + reranker | 0.92 | 0.84 | 0.695 |

By page all three look equal. By passage, hybrid search finds the answer for 21 questions and vector search for 18. The reranker finds no more answers, but places them nearer the top.

**By page, all chunk settings**

Each cell shows hit rate @5 / MRR. The last column is the default configuration.

| Setup | 500 characters | 800 characters | 800 characters + table rows |
|---|---|---|---|
| Vector search only | 0.76 / 0.648 | 0.92 / 0.748 | 0.92 / 0.748 |
| Hybrid (vector + BM25) | 0.88 / 0.587 | 0.92 / 0.695 | 0.92 / 0.665 |
| Hybrid + reranker | 0.88 / 0.741 | 0.92 / 0.735 | 0.92 / 0.741 |

Measured with `nomic-embed-text` on a laptop CPU. Overlap was 150 characters for size 800 and 100 for size 500.

- Chunks of 800 characters had the higher hit rate in every mode, so 800 is the default.
- Hybrid search helped when vector search was weak (size 500: 0.76 to 0.88). At size 800 it did not improve the hit rate by page and lowered MRR, but it found the right passage more often (table above).
- Adding table rows with their column names did not change the hit rate, but in a small check it corrected a value that the model had read from the wrong table row.
- With 25 questions, one question moves the hit rate by 0.04, so differences of one or two questions are not conclusive. Even the three-question gap between vector and hybrid search should be confirmed with more questions.

The reasons behind these numbers are in [docs/LEARNING_NOTES.md](docs/LEARNING_NOTES.md).

**Answers from the running app.** All 25 questions were also sent to `/ask` with the default settings (hybrid search, 5 passages, `llama3.2:3b`), and each answer was compared with the expected one.

| Result | Questions |
|---|---|
| Correct | 21 of 25 (84%) |
| Wrong or incomplete | 2 |
| Refused ("I could not find this in the documents") although the answer is in the PDFs | 2 |

The four failures all started in retrieval:

| Question | What happened |
|---|---|
| SRAM of the Arduino UNO R3 | Answered 16 kB instead of 2 kB: right page, but the passage described a different chip |
| Deep sleep current of the Nano ESP32 | Refused: right page, but the passage did not contain the value |
| Power supply of the Raspberry Pi 4 | Refused: the right page was not in the top 5 |
| Motor size compared with its load | Missed the 75% rule: the right page was not in the top 5 |

These are the same four questions that hybrid search misses when results are counted by passage. This was a single run, graded by comparing answers rather than with an automatic metric. The motor question timed out after 400 seconds and was asked again.

**Automatic scoring (optional).** `eval/run_ragas.py` scores faithfulness and answer relevancy with RAGAS. It needs its own virtual environment (`pip install -r requirements-eval.txt`) and a strong judge model for reliable scores.

| Metric | Score |
|---|---|
| Faithfulness | _not measured yet_ |
| Answer relevancy | _not measured yet_ |

## Limitations

- **Speed:** on a laptop without a graphics card, the first word of an answer takes 39 to 54 seconds with `llama3.2:3b`, because the model reads five passages first. The passages found are shown after about 3 seconds. In the 25-question run, most complete answers took between 40 seconds and 4.5 minutes; one took over 15 minutes when the laptop was low on memory.
- **Citations can be wrong:** the small model sometimes cites a passage that does not contain the statement. The UI shows each passage so it can be checked.
- **No login:** do not expose the app to the internet without protection, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
- **No OCR:** scanned PDFs without a text layer cannot be read.

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
ruff check .
pytest --cov=app
cd frontend && npm ci && npm test && npm run build
```

The API tests run the whole pipeline on small generated PDFs with an in-memory Qdrant and a fake model server.

## Project structure

```
factory-rag-assistant/
├── app/
│   ├── config.py      # settings from .env
│   ├── llm.py         # Ollama / OpenAI chat and embeddings
│   ├── chunking.py    # text splitting with overlap
│   ├── fusion.py      # tokenizer and Reciprocal Rank Fusion
│   ├── tables.py      # table rows with column names
│   ├── guard.py       # prompt-injection guard
│   ├── tracing.py     # optional Langfuse tracing
│   ├── ingest.py      # PDF -> chunks -> Qdrant + BM25 store
│   ├── retrieval.py   # hybrid search + optional reranker
│   ├── rag.py         # prompt with citations, answer
│   └── main.py        # FastAPI endpoints
├── eval/
│   ├── questions.jsonl
│   ├── run_eval.py    # retrieval: hit rate and MRR
│   └── run_ragas.py   # answer quality, optional
├── scripts/
│   └── download_docs.py  # fetch the PDFs in data/SOURCES.md
├── frontend/          # React chat UI, served by nginx in Docker
├── tests/
├── data/              # documents (not committed)
├── docs/
│   ├── LEARNING_NOTES.md  # why each part is built the way it is
│   ├── DEPLOYMENT.md
│   └── BUILD_PLAN.md
├── Dockerfile
├── docker-compose.yml
├── docker-compose.prod.yml  # restart settings for a server
└── .github/workflows/ci.yml
```

## Roadmap

- [x] React chat UI with streaming answers and clickable citations
- [ ] RAGAS scores with a strong judge model (the script is ready)
- [x] Tracing with Langfuse
- [x] Table-aware PDF parsing for datasheets
- [x] Basic guard against prompt injection in documents
- [x] Measure retrieval by passage, not only by page
- [ ] Send the neighbouring passages of each hit to the model
- [ ] More evaluation questions, then tune BM25 (common words) and the RRF weights
- [ ] OCR for scanned PDFs
- [ ] Authentication and per-team document collections



## License

MIT
