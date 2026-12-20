"""Retrieval metrics. Precision/recall use RAGAS's ID-based metrics; rank
metrics (hit@k, MRR, nDCG) are computed here.

Relevance: a retrieved chunk is relevant if it covers (>= 50%) any evidence
quote of the question. Recall is per evidence quote: a quote counts as found
if any retrieved chunk covers it (overlapping chunks are alternatives, not
separate requirements).
"""
from __future__ import annotations

import asyncio
import math

from ragas.dataset_schema import SingleTurnSample
from ragas.metrics import _IDBasedContextPrecision, _IDBasedContextRecall

from eval.common import Question

_P = _IDBasedContextPrecision()
_R = _IDBasedContextRecall()


def score(q: Question, retrieved_ids: list[str], k: int) -> dict[str, float]:
    top = retrieved_ids[:k]
    # Precision: retrieved chunk ids vs. every chunk that covers some quote.
    p = asyncio.run(_P.single_turn_ascore(SingleTurnSample(
        retrieved_context_ids=top or ["<none>"], reference_context_ids=sorted(q.relevant))))
    # Recall: relabel each retrieved chunk with the quote(s) it covers.
    labels = [f"ev{i}" for i, acc in enumerate(q.acceptable) for cid in top if cid in acc]
    r = asyncio.run(_R.single_turn_ascore(SingleTurnSample(
        retrieved_context_ids=labels or ["<none>"],
        reference_context_ids=[f"ev{i}" for i in range(len(q.acceptable))])))
    rel = [1 if cid in q.relevant else 0 for cid in retrieved_ids]
    first = next((i for i, x in enumerate(rel) if x), None)
    dcg = sum(x / math.log2(i + 2) for i, x in enumerate(rel[:10]))
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(q.relevant), 10)))
    return {
        "context_precision": float(p),
        "context_recall": float(r),
        f"hit@{k}": 1.0 if first is not None and first < k else 0.0,
        "mrr@10": 1 / (first + 1) if first is not None and first < 10 else 0.0,
        "ndcg@10": dcg / ideal if ideal else 0.0,
    }
