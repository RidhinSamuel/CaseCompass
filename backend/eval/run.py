"""Run one retrieval variant over the question set and save per-question scores.

    python -m eval.run --variant v0 [--split dev] [--k 5] [--docs cap_03,cap_04]

The default split is `dev`. `--split test` or `all` (which includes test) is
refused unless `--final` is given, and a variant can be run with `--final` only
once (see eval/guard.py). Writes eval/results/<variant>_dev.json for dev runs
and eval/results/<variant>.json for final runs, unless `--out` is given.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from collections import defaultdict
from pathlib import Path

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
from eval.guard import check_split_allowed, write_lock

os.environ["DATABASE_URL"] = database_url()

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.services.embeddings import embed_query  # noqa: E402
from eval.metrics import score, summarize  # noqa: E402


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


def check_out_path(name: str | None, split: str, variant: str | None = None) -> Path | None:
    """`--out <name>` must be a plain file name in the results directory and must not replace an
    existing result of another split: a dev run would otherwise overwrite a committed final run
    (T-U1-3). Refuses with SystemExit before any work is done."""
    if name is None:
        return None
    target = RESULTS / name
    if Path(name).name != name:
        raise SystemExit(f"--out must be a plain file name in {RESULTS.name}/, not a path: {name}")
    if target.exists():
        try:
            data = json.loads(target.read_text())
            existing, existing_variant = data.get("split"), data.get("variant")
        except (ValueError, OSError, AttributeError):
            existing = existing_variant = None
        if variant is not None and existing_variant not in (None, variant):
            raise SystemExit(
                f"--out {name}: refusing to overwrite the result of variant {existing_variant!r} "
                f"with a run of variant {variant!r} (T-R3-7).")
        if existing != split:
            raise SystemExit(
                f"--out {name}: refusing to overwrite an existing result of split "
                f"{existing!r} with a {split!r} run. Choose another name (dev runs: <name>_dev.json).")
    return target


def main(argv: list[str] | None = None) -> dict[str, float]:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--final", action="store_true",
                    help="allow --split test/all; one run per variant (writes a lock file)")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--docs", default=None, help="comma-separated doc ids (default: all)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    check_split_allowed(args.split, args.final, args.variant)
    out_path = check_out_path(args.out, args.split, args.variant)
    docs = args.docs.split(",") if args.docs else None

    engine = create_engine(database_url())
    search = retriever(args.variant)
    with Session(engine) as db:
        idx = chunk_index(db)
        texts = {d["doc_id"]: (DATASET / "corpus" / f"{d['doc_id']}.txt").read_text()
                 for d in load_corpus()}
        questions = load_questions(args.split, docs)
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

    scored = [r for r in rows if "context_precision" in r]
    keys = [k for k in scored[0] if k not in ("qid", "type", "split", "retrieved")]
    summary = {k: round(statistics.mean(r[k] for r in scored), 4) for k in keys}

    RESULTS.mkdir(exist_ok=True)
    default_name = f"{args.variant}.json" if args.final else f"{args.variant}_dev.json"
    out = out_path or RESULTS / default_name
    out.write_text(json.dumps({
        "variant": args.variant, "split": args.split, "k": args.k,
        "n_questions": len(rows), "n_answerable": len(scored),
        "summary": summarize(scored, tuple(keys), seed=0), "bootstrap_seed": 0,
        "latency_ms": {"p50": statistics.median(latencies),
                       "p95": sorted(latencies)[int(0.95 * (len(latencies) - 1))]},
        "questions": rows,
    }, indent=1))
    if args.final:
        write_lock(args.split, args.variant)
    print(args.variant, len(scored), "answerable questions", summary)
    return summary


if __name__ == "__main__":
    main()
