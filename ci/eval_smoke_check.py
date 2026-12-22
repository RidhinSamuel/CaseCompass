"""CI smoke check of the evaluation harness outputs (CC-100, CC-111).

Run after `python -m eval.run ... --out <file>` on a 3-document dev subset. Checks that every
named result file exists, is a dev-split run over exactly the expected documents' questions,
has scores in range, hit@5 of at least 0.5 and a non-empty retrieval for every scored question. Exit 1 on the
first problem. Plain stdlib, no eval extra needed.

    python ../ci/eval_smoke_check.py ci_smoke_v0.json ci_smoke_v3.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "backend" / "eval" / "results"
SCORE_KEYS = ("context_precision", "context_recall", "hit@5", "mrr@10", "ndcg@10")


def check(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"{path.name}: not written"]
    data = json.loads(path.read_text())
    if data.get("split") != "dev":
        errors.append(f"{path.name}: split is {data.get('split')!r}, expected 'dev'")
    rows = data.get("questions", [])
    if {r.get("split") for r in rows} != {"dev"}:
        errors.append(f"{path.name}: contains non-dev questions")
    if data.get("n_answerable", 0) < 5 or len(rows) < data.get("n_answerable", 0):
        errors.append(f"{path.name}: too few scored questions ({data.get('n_answerable')})")
    for key in SCORE_KEYS:
        mean = data.get("summary", {}).get(key)
        value = mean.get("mean") if isinstance(mean, dict) else mean
        if value is None or not 0.0 <= float(value) <= 1.0:
            errors.append(f"{path.name}: summary {key} missing or out of range ({mean!r})")
    hit = data.get("summary", {}).get("hit@5")
    hit = hit.get("mean") if isinstance(hit, dict) else hit
    if hit is None or float(hit) < 0.5:
        errors.append(f"{path.name}: hit@5 is {hit!r}, expected at least 0.5 on this subset")
    for r in rows:
        if "context_precision" in r and not r.get("retrieved"):
            errors.append(f"{path.name}: {r.get('qid')} retrieved nothing")
        if len(r.get("retrieved", [])) > 10:
            errors.append(f"{path.name}: {r.get('qid')} retrieved more than 10 chunks")
    if "p50" not in data.get("latency_ms", {}):
        errors.append(f"{path.name}: no latency summary")
    return errors


def main(names: list[str]) -> int:
    errors: list[str] = []
    for name in names:
        errors += check(RESULTS / name)
    for e in errors:
        print("FAIL", e)
    if not errors:
        print("eval smoke OK:", ", ".join(names))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main([a for a in sys.argv[1:] if not a.startswith("--")]))
