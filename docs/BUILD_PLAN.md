# Build plan (4 weeks, evenings and weekends)

## Week 1: Make it work
- [ ] Install Ollama, pull a chat and an embedding model
- [ ] Collect 10–30 public PDFs (see data/README.md)
- [ ] Run Qdrant with Docker, run `/ingest` and `/ask`
- [ ] Write 20 evaluation questions in `eval/questions.jsonl`

## Week 2: Make it good
- [ ] Run `python -m eval.run_eval` for vector-only, hybrid and hybrid + reranker
- [ ] Try two chunk sizes and keep the better one
- [ ] Fill the evaluation table in the README with your real numbers

## Week 3: Make it usable
- [ ] Build a small React chat UI with streaming and clickable citations
- [ ] Record a demo GIF and add it to the README
- [ ] Deploy (for example a small cloud VM, or Hugging Face Spaces for the UI)

## Week 4: Make it visible
- [ ] Write the "What I learned" section
- [ ] Pin the repo on your GitHub profile
- [ ] Post on LinkedIn: problem, architecture diagram, one result, one lesson
- [ ] Add the project to your CV with your measured numbers

## Interview questions to be ready for
- Why hybrid search, and when does BM25 beat embeddings?
- How do you stop the model from making things up?
- How did you choose chunk size and overlap?
- How would you scale this to 100,000 documents?
- How do you evaluate a RAG system?
