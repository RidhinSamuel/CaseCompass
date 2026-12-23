"""Retrieval metrics: precision, recall, hit@k, MRR@10 and nDCG@10.

Relevance: a retrieved chunk is relevant if it covers (>= 50%) any evidence
quote of the question. Recall is per evidence quote: a quote counts as found
if any retrieved chunk covers it (overlapping chunks are alternatives, not
separate requirements).

`score` is plain arithmetic, so it needs no extra packages and the unit tests
can run it in CI. Precision and recall are the same formulas as RAGAS's
ID-based context precision / recall (RAGAS compares sets of ids:
precision = |retrieved & reference| / |retrieved|, recall = |retrieved &
reference| / |reference|). `score_ragas` calls RAGAS itself, so a test can
check the two agree whenever the `eval` extra is installed.
"""
from __future__ import annotations

import math

from eval.common import Question

NONE_ID = "<none>"


def precision_ids(retrieved: list[str], reference: list[str]) -> float:
    """Share of the (distinct) retrieved ids that are in the reference set."""
    got = set(retrieved)
    if not got:
        return float("nan")
    return len(got & set(reference)) / len(got)


def recall_ids(retrieved: list[str], reference: list[str]) -> float:
    """Share of the reference ids that were retrieved."""
    ref = set(reference)
    if not ref:
        return float("nan")
    return len(ref & set(retrieved)) / len(ref)


def _quote_labels(q: Question, top: list[str]) -> list[str]:
    """Relabel each retrieved chunk with the evidence quote(s) it covers."""
    return [f"ev{i}" for i, acc in enumerate(q.acceptable) for cid in top if cid in acc]


def score(q: Question, retrieved_ids: list[str], k: int) -> dict[str, float]:
    top = retrieved_ids[:k]
    # Precision: retrieved chunk ids vs. every chunk that covers some quote.
    # An empty result counts as 0, not as undefined.
    p = precision_ids(top, sorted(q.relevant)) if top else 0.0
    # Recall over quotes: a quote is found if any retrieved chunk covers it.
    r = recall_ids(_quote_labels(q, top), [f"ev{i}" for i in range(len(q.acceptable))])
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


def score_ragas(q: Question, retrieved_ids: list[str], k: int) -> tuple[float, float]:
    """(precision, recall) computed by RAGAS itself. Needs the `eval` extra."""
    import asyncio

    from ragas.dataset_schema import SingleTurnSample
    from ragas.metrics import _IDBasedContextPrecision, _IDBasedContextRecall

    top = retrieved_ids[:k]
    p = asyncio.run(_IDBasedContextPrecision().single_turn_ascore(SingleTurnSample(
        retrieved_context_ids=top or [NONE_ID], reference_context_ids=sorted(q.relevant))))
    labels = _quote_labels(q, top)
    r = asyncio.run(_IDBasedContextRecall().single_turn_ascore(SingleTurnSample(
        retrieved_context_ids=labels or [NONE_ID],
        reference_context_ids=[f"ev{i}" for i in range(len(q.acceptable))])))
    return float(p), float(r)


def bootstrap_ci(values: list[float], n: int = 5000, seed: int = 0) -> tuple[float, float]:
    """95% percentile-bootstrap interval of the mean of `values` (per-question scores
    or per-question differences). The seed is fixed so a run is reproducible."""
    import random
    import statistics

    if not values:
        raise ValueError("no values")
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


METRIC_KEYS = ("context_precision", "context_recall", "hit@5", "mrr@10", "ndcg@10")


def summarize(rows: list[dict], keys: tuple[str, ...] = METRIC_KEYS, seed: int = 0) -> dict:
    """Mean and 95% bootstrap CI per metric over the scored (answerable) rows."""
    import statistics

    out = {}
    for key in keys:
        vals = [r[key] for r in rows if key in r]
        if vals:
            lo, hi = bootstrap_ci(vals, seed=seed)
            out[key] = {"mean": round(statistics.mean(vals), 4),
                        "ci95": [round(lo, 4), round(hi, 4)]}
    return out
