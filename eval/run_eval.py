"""Measure retrieval quality: hit rate @k and MRR on eval/questions.jsonl.

Run all three setups and paste the table into the README:
    python -m eval.run_eval --mode vector
    python -m eval.run_eval --mode hybrid
    python -m eval.run_eval --mode rerank

To compare another chunk size without losing the current index, ingest into a second one:
set CHUNK_SIZE, CHUNK_OVERLAP, COLLECTION and CHUNKS_PATH as environment variables, run
`python -m app.ingest`, then run this script with the same variables.
"""
import argparse
import json
from pathlib import Path

from app.config import settings
from app.retrieval import Retriever

QUESTIONS = Path(__file__).parent / "questions.jsonl"


def is_match(chunk: dict, item: dict) -> bool:
    if chunk["source"] != item["expected_source"]:
        return False
    if "expected_page" not in item:
        return True
    pages = item["expected_page"]  # one page, or a list when the same fact is on several pages
    return chunk["page"] in (pages if isinstance(pages, list) else [pages])


def hit_rate_by_type(items: list[dict], ranks: list[int | None]) -> dict[str, str]:
    """Hits per question type, as "found/total", to see where a search mode helps."""
    result = {}
    for kind in sorted({item.get("type", "other") for item in items}):
        group = [rank for item, rank in zip(items, ranks) if item.get("type", "other") == kind]
        result[kind] = f"{sum(rank is not None for rank in group)}/{len(group)}"
    return result


def evaluate(mode: str, k: int) -> dict:
    settings.use_bm25 = mode in ("hybrid", "rerank")
    settings.use_reranker = mode == "rerank"
    retriever = Retriever()

    items = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    ranks: list[int | None] = []
    for item in items:
        results = retriever.search(item["question"], top_k=k)
        ranks.append(next((i for i, c in enumerate(results, start=1) if is_match(c, item)), None))

    return {
        "mode": mode,
        "chunk_size": settings.chunk_size,
        "questions": len(items),
        f"hit_rate@{k}": round(sum(r is not None for r in ranks) / len(items), 3),
        "mrr": round(sum(1 / r for r in ranks if r) / len(items), 3),
        "by_type": hit_rate_by_type(items, ranks),
        "missed": [item["question"] for item, rank in zip(items, ranks) if rank is None],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["vector", "hybrid", "rerank"], default="hybrid")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.mode, args.k), indent=2, ensure_ascii=False))
