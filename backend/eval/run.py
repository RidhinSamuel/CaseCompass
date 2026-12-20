"""Run one retrieval variant over the question set and save per-question scores.

    python -m eval.run --variant v0 [--split dev|test|all] [--k 5]

Writes eval/results/<variant>.json.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from collections import defaultdict

from eval.common import (
    DATASET,
    EVAL_USER_ID,
    RESULTS,
    attach_references,
    chunk_spans,
    database_url,
    load_corpus,
    load_questions,
)

os.environ["DATABASE_URL"] = database_url()

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.services.embeddings import embed_query  # noqa: E402
from eval.metrics import score  # noqa: E402


def retriever(variant: str):
    """Return fn(db, query, qvec, top_k) -> [chunk_id, ...] for a variant."""
    if variant == "v0":
        from eval.legacy import v0_search
        return lambda db, q, v, k: [cid for cid, _ in v0_search(db, EVAL_USER_ID, q, v, k)]
    from eval.variants import get_variant  # added with the new retrieval code
    return get_variant(variant)


def chunk_index(db: Session) -> dict[str, list[tuple[str, int, int]]]:
    rows = db.execute(text(
        "SELECT c.id, c.content, c.chunk_metadata->>'eval_doc_id' AS doc_id "
        "FROM document_chunks c WHERE c.user_id = :u ORDER BY doc_id, c.chunk_index"),
        {"u": EVAL_USER_ID}).all()
    by_doc: dict[str, list] = defaultdict(list)
    for r in rows:
        by_doc[r.doc_id].append((str(r.id), r.content))
    out = {}
    for doc_id, items in by_doc.items():
        raw = (DATASET / "corpus" / f"{doc_id}.txt").read_text()
        spans = chunk_spans(raw, [c for _, c in items])
        out[doc_id] = [(cid, s, e) for (cid, _), (s, e) in zip(items, spans, strict=True)]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--split", default="all", choices=["dev", "test", "all"])
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    engine = create_engine(database_url())
    search = retriever(args.variant)
    with Session(engine) as db:
        idx = chunk_index(db)
        texts = {d["doc_id"]: (DATASET / "corpus" / f"{d['doc_id']}.txt").read_text()
                 for d in load_corpus()}
        questions = [q for q in load_questions()
                     if args.split == "all" or q.split == args.split]
        attach_references([q for q in questions if q.evidence], idx, texts)

        rows, latencies = [], []
        for q in questions:
            qvec = embed_query(q.question)
            t0 = time.perf_counter()
            ids = search(db, q.question, qvec, 10)
            latencies.append((time.perf_counter() - t0) * 1000)
            db.rollback()  # end the read transaction (SET LOCAL settings reset)
            row = {"qid": q.qid, "type": q.type, "split": q.split, "retrieved": ids[:10]}
            if q.evidence:
                row.update(score(q, ids, args.k))
            rows.append(row)

    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / (args.out or f"{args.variant}.json")
    out.write_text(json.dumps({
        "variant": args.variant, "split": args.split, "k": args.k,
        "latency_ms": {"p50": statistics.median(latencies),
                       "p95": sorted(latencies)[int(0.95 * (len(latencies) - 1))]},
        "questions": rows,
    }, indent=1))
    scored = [r for r in rows if "context_precision" in r]
    keys = [k for k in scored[0] if k not in ("qid", "type", "split", "retrieved")]
    summary = {k: round(statistics.mean(r[k] for r in scored), 4) for k in keys}
    print(args.variant, len(scored), "answerable questions", summary)


if __name__ == "__main__":
    main()
