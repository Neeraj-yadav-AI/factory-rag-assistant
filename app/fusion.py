"""Tokenizer for BM25 and Reciprocal Rank Fusion. No external dependencies."""
import re


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens. Keeps part numbers like 'LM317-T' as 'lm317' and 't'."""
    return re.findall(r"\w+", text.lower())


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Merge ranked id lists. An id ranked high in several lists ends up first.

    score(id) = sum over lists of 1 / (k + rank), rank starting at 1.
    """
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores, key=lambda doc_id: scores[doc_id], reverse=True)
