"""Reciprocal Rank Fusion (RRF).

Each retrieval branch (dense vector search, BM25) gives a ranked list. RRF
scores an item by its positions only:

    score(item) = sum over lists containing it of 1 / (k + rank)    (rank starts at 1)

so the branches' raw scores, which live on unrelated scales, never need to be
compared. An item found by only one branch still gets that branch's term, so
keyword-only or vector-only hits are kept.
"""
from __future__ import annotations

from collections.abc import Hashable, Sequence
from typing import TypeVar

T = TypeVar("T", bound=Hashable)


def rrf(ranked_lists: Sequence[Sequence[T]], k: int = 60) -> list[tuple[T, float]]:
    """Fuse ranked lists; returns (item, score) sorted by score, best first.

    Ties keep the order in which items were first seen (list order, then rank).
    """
    scores: dict[T, float] = {}
    for ranked in ranked_lists:
        for rank, item in enumerate(ranked, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    # dicts keep insertion order and sorted() is stable, so ties stay deterministic.
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
