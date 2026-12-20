"""Retrieval variants built from the app's own pipeline pieces
(app/services/hybrid_search.py), for the ablation:

    v1  dense only                 (vector branch ranking)
    v2  BM25 only                  (keyword branch ranking)
    v3  RRF(dense, BM25)
    v4  RRF(dense, BM25) + cross-encoder re-rank   <- the shipped pipeline
    v5  dense + cross-encoder re-rank (isolates the re-ranker's gain)
"""
from __future__ import annotations

from app.services.hybrid_search import apply_rerank, fuse, retrieve_candidates
from eval.common import EVAL_USER_ID

BRANCHES = {"v1": ("vector",), "v2": ("bm25",), "v3": ("vector", "bm25"),
            "v4": ("vector", "bm25"), "v5": ("vector",)}
RERANKED = {"v4", "v5"}


def get_variant(name: str):
    if name not in BRANCHES:
        raise SystemExit(f"unknown variant {name}; choose v0 or one of {sorted(BRANCHES)}")

    def search(db, query: str, qvec: list[float], top_k: int) -> list[str]:
        cands = retrieve_candidates(db, user_id=EVAL_USER_ID, query_text=query,
                                    query_embedding=qvec)
        ranked = fuse(cands, BRANCHES[name])
        if name in RERANKED:
            ranked = apply_rerank(query, ranked)
        return [str(c.chunk_id) for c in ranked[:top_k]]

    return search
