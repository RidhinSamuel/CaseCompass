"""Compare variants: mean scores per split with 95% paired-bootstrap CIs of
the difference against a baseline.

    python -m eval.report v0_dev v1_dev v2_dev v3_dev dev_baseline --baseline v0_dev --split dev
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from datetime import date

from eval.common import RESULTS

METRICS = ["context_precision", "context_recall", "hit@5", "mrr@10", "ndcg@10"]


def load(v: str) -> dict:
    return json.loads((RESULTS / f"{v}.json").read_text())


def boot_ci(diffs: list[float], n: int = 5000, seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("variants", nargs="+")
    ap.add_argument("--baseline", default="v0")
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    data = {v: load(v) for v in args.variants}
    base = {r["qid"]: r for r in data[args.baseline]["questions"] if "context_precision" in r}
    lines = [f"# Retrieval evaluation ({args.split} split)", "",
             f"Generated {date.today()}. k = {data[args.baseline]['k']}. "
             f"Baseline: `{args.baseline}`. CIs are 95% paired bootstrap of the "
             "difference vs. the baseline.", ""]
    lines.append("| Variant | n | " + " | ".join(METRICS) + " | p50 ms | p95 ms |")
    lines.append("|---" * (len(METRICS) + 4) + "|")
    for v, d in data.items():
        rows = [r for r in d["questions"] if "context_precision" in r
                and (args.split == "all" or r["split"] == args.split)]
        cells = []
        for m in METRICS:
            mean = statistics.mean(r[m] for r in rows)
            if v == args.baseline:
                cells.append(f"{mean:.3f}")
            else:
                diffs = [r[m] - base[r["qid"]][m] for r in rows]
                lo, hi = boot_ci(diffs)
                cells.append(f"{mean:.3f} ({statistics.mean(diffs):+.3f} [{lo:+.3f}, {hi:+.3f}])")
        lat = d["latency_ms"]
        lines.append(f"| {v} | {len(rows)} | " + " | ".join(cells)
                     + f" | {lat['p50']:.0f} | {lat['p95']:.0f} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        (RESULTS / args.out).write_text(text)


if __name__ == "__main__":
    main()
