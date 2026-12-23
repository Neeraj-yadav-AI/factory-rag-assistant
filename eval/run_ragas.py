"""Measure answer quality with RAGAS on eval/questions.jsonl. Optional and slow.

- faithfulness: share of the statements in the answer that the retrieved passages support
- answer relevancy: how directly the answer addresses the question

A judge LLM gives the scores, so they are only as good as the judge. In our trial llama3.2:3b returned
invalid output for 3 of 4 scores, so use a stronger judge for real numbers. A cloud judge receives the
questions, answers and passages.

    pip install -r requirements-eval.txt
    python -m eval.run_ragas --limit 2                       # judge = the local CHAT_MODEL
    python -m eval.run_ragas --judge openai --judge-model <chat model> --judge-embed-model <embedding model>
"""
import argparse
import asyncio
import json
from collections.abc import Awaitable
from pathlib import Path

from openai import AsyncOpenAI

from app.config import settings
from app.llm import chat
from app.rag import NOT_FOUND, build_messages
from app.retrieval import Retriever

from .run_eval import QUESTIONS


def generate_answers(items: list[dict]) -> list[dict]:
    """Answer each question like /ask does, but keep the passages because the judge needs them."""
    retriever = Retriever()
    rows = []
    for item in items:
        chunks = retriever.search(item["question"])
        answer = chat(build_messages(item["question"], chunks)) if chunks else NOT_FOUND
        rows.append({"question": item["question"], "answer": answer, "contexts": [c["text"] for c in chunks]})
    return rows


async def score_answers(rows: list[dict], judge: str, model: str, embed_model: str) -> None:
    """Add both scores to each row. None means the judge failed, so failures are not hidden."""
    from ragas.embeddings.base import embedding_factory  # optional dependency
    from ragas.llms import llm_factory
    from ragas.metrics.collections import AnswerRelevancy, Faithfulness

    if judge == "openai":
        client = AsyncOpenAI(api_key=settings.openai_api_key)
    else:
        client = AsyncOpenAI(base_url=settings.ollama_base_url, api_key="ollama")
    llm = llm_factory(model, client=client)
    embeddings = embedding_factory("openai", model=embed_model, client=client)
    faithfulness = Faithfulness(llm=llm)
    relevancy = AnswerRelevancy(llm=llm, embeddings=embeddings)

    for row in rows:
        question, answer = row["question"], row["answer"]
        row["faithfulness"] = await score_or_none(
            faithfulness.ascore(user_input=question, response=answer, retrieved_contexts=row["contexts"])
        )
        row["answer_relevancy"] = await score_or_none(relevancy.ascore(user_input=question, response=answer))


async def score_or_none(scoring: Awaitable) -> float | None:
    """Small judges often return invalid JSON, which raises. Keep going and count it as not scored."""
    try:
        return float((await scoring).value)
    except Exception as exc:  # noqa: BLE001 - the error type depends on the judge's provider
        print(f"judge failed: {type(exc).__name__}")
        return None


def summarise(rows: list[dict]) -> dict:
    """Average the scores. Refusals are left out: they make no claims, so there is nothing to score."""
    answered = [r for r in rows if NOT_FOUND not in r["answer"]]
    summary = {"questions": len(rows), "refused": len(rows) - len(answered)}
    for name in ("faithfulness", "answer_relevancy"):
        # NaN (a value that is not equal to itself) is what RAGAS returns when it finds no statements.
        scores = [r[name] for r in answered if r[name] is not None and r[name] == r[name]]
        summary[name] = round(sum(scores) / len(scores), 3) if scores else None
        summary[f"{name}_scored"] = len(scores)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--judge", choices=["ollama", "openai"], default="ollama")
    parser.add_argument("--judge-model", help="default for ollama: CHAT_MODEL")
    parser.add_argument("--judge-embed-model", help="default for ollama: EMBED_MODEL")
    parser.add_argument("--limit", type=int, help="only the first N questions")
    parser.add_argument("--out", type=Path, default=Path("eval/ragas_results.json"))
    args = parser.parse_args()
    if args.judge == "openai" and not (args.judge_model and args.judge_embed_model and settings.openai_api_key):
        parser.error("--judge openai needs --judge-model, --judge-embed-model and OPENAI_API_KEY in .env")

    judge_model = args.judge_model or settings.chat_model
    lines = [line for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = generate_answers([json.loads(line) for line in lines[: args.limit]])
    asyncio.run(score_answers(rows, args.judge, judge_model, args.judge_embed_model or settings.embed_model))
    summary = {"answer_model": settings.chat_model, "judge_model": judge_model, **summarise(rows)}
    args.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))
