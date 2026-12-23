"""Hybrid retrieval: Qdrant vector search + BM25, merged with Reciprocal Rank Fusion, optional reranker."""
import json
from pathlib import Path

from qdrant_client import QdrantClient
from rank_bm25 import BM25Okapi

from .config import settings
from .fusion import reciprocal_rank_fusion, tokenize
from .llm import embed
from .tracing import observe


class Retriever:
    def __init__(self) -> None:
        path = Path(settings.chunks_path)
        if not path.exists():
            raise FileNotFoundError("No index yet. Call /ingest first.")
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        self.chunks = {row["id"]: row for row in rows}
        self.ids = list(self.chunks)
        self.bm25 = BM25Okapi([tokenize(self.chunks[i]["text"]) for i in self.ids])
        self.qdrant = QdrantClient(url=settings.qdrant_url)
        self._reranker = None

    def vector_search(self, query: str, limit: int) -> list[str]:
        vector = embed([settings.embed_query_prefix + query])[0]
        hits = self.qdrant.query_points(settings.collection, query=vector, limit=limit).points
        return [str(hit.id) for hit in hits]

    def keyword_search(self, query: str, limit: int) -> list[str]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [self.ids[i] for i in order[:limit] if scores[i] > 0]

    def rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        if self._reranker is None:
            from sentence_transformers import CrossEncoder  # optional dependency

            self._reranker = CrossEncoder(settings.reranker_model)
        scores = self._reranker.predict([(query, c["text"]) for c in candidates])
        ranked = sorted(zip(scores, range(len(candidates))), reverse=True)
        return [candidates[i] for _, i in ranked]

    @observe("retrieval", as_type="retriever")
    def search(self, query: str, top_k: int | None = None) -> list[dict]:
        top_k = top_k or settings.top_k
        pool = top_k * 4
        rankings = [self.vector_search(query, pool)]
        if settings.use_bm25:
            rankings.append(self.keyword_search(query, pool))
        fused = reciprocal_rank_fusion(rankings)[:pool]
        candidates = [self.chunks[i] for i in fused if i in self.chunks]
        if settings.use_reranker and candidates:
            candidates = self.rerank(query, candidates)
        return candidates[:top_k]
