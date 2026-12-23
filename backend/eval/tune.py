"""Parameter tuning on the DEV split only, with an append-only ledger (CC-113, CC-114).

    python -m eval.tune run NAME key=value [key=value ...] [--note "why"]
    python -m eval.tune render          # rebuild results/tuning_ledger.md from the JSON

Every call is one trial. It re-ranks the retrieval of the 50 dev questions
(46 answerable) with the given settings and appends a record to
`results/tuning_ledger.json` (never rewritten, never pruned); `render` turns
that file into the readable table `results/tuning_ledger.md`.

Settings (key=value) and their production counterparts:

    candidates   RETRIEVAL_CANDIDATES  per-branch pool, default 50
    rrf_k        RRF_K                 default 60
    rerank_n     RERANK_CANDIDATES     chunks sent to the cross-encoder, default 30
    k1, b        BM25_K1, BM25_B       defaults 1.2, 0.75
    top_k        final chunks returned (the API's `top_k`), default 5
    per_doc_cap  max chunks per document in the final list (experiment; no such setting exists)
    min_score    drop re-ranked chunks whose sigmoid score is below this (experiment; none exists)

No test-split question is parsed, scored or logged: the questions are loaded with
split="dev" (`load_questions` skips other-split lines before decoding them, see
T-A6-4) and `run_trial` asserts it. The pipeline pieces (`retrieve_candidates`, `fuse`,
`apply_rerank`) are the app's own functions; only the cross-encoder call is
wrapped in a cache keyed by (query, passage) so repeated trials stay fast. The
cache holds the model's own outputs, so cached and uncached runs agree.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from eval.common import (
    DATASET,
    EVAL_USER_ID,
    RESULTS,
    Question,
    attach_references,
    database_url,
    load_corpus,
    load_questions,
)

LEDGER_JSON = RESULTS / "tuning_ledger.json"
LEDGER_MD = RESULTS / "tuning_ledger.md"
SUMMARY_MARKER = "<!-- summary below is written by hand; `render` keeps it -->"
BOOTSTRAP_SEED = 0
# A change smaller than this (about one question's worth of hit@5 at n = 46) is
# not treated as a signal.
MIN_SIGNAL = 0.01


@dataclass(frozen=True)
class Trial:
    candidates: int = 50
    rrf_k: int = 60
    rerank_n: int = 30
    k1: float = 1.2
    b: float = 0.75
    top_k: int = 5
    per_doc_cap: int | None = None
    min_score: float | None = None

    def diff(self) -> dict:
        base = asdict(Trial())
        return {k: v for k, v in asdict(self).items() if v != base[k]}


def parse_settings(pairs: list[str]) -> Trial:
    t = Trial()
    for p in pairs:
        key, _, raw = p.partition("=")
        if key not in asdict(t):
            raise SystemExit(f"unknown setting {key!r}; choose from {sorted(asdict(t))}")
        typ = float if key in ("k1", "b", "min_score") else int
        t = replace(t, **{key: None if raw.lower() in ("none", "") else typ(raw)})
    return t


# --------------------------------------------------------------------- engine

class Engine:
    """Dev-split retrieval with cached candidates and cached cross-encoder scores."""

    def __init__(self) -> None:
        os.environ["DATABASE_URL"] = database_url()
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session

        from app.services import hybrid_search as hs
        from app.services.embeddings import embed_query
        from eval.run import chunk_index

        self.hs = hs
        self.db = Session(create_engine(database_url()))
        questions = load_questions("dev")
        assert questions and all(q.split == "dev" for q in questions)  # never the test split
        texts = {d["doc_id"]: (DATASET / "corpus" / f"{d['doc_id']}.txt").read_text()
                 for d in load_corpus()}
        attach_references([q for q in questions if q.evidence], chunk_index(self.db), texts)
        self.questions = questions
        self.qvec = {q.qid: embed_query(q.question) for q in questions}
        self._cands: dict[tuple, list] = {}
        self._cache_path = Path(os.environ.get(
            "EVAL_CACHE_DIR", Path.home() / ".cache" / "casecompass-eval")) / "rerank_scores.json"
        self._rr: dict[str, float] = {}
        if self._cache_path.exists():
            self._rr = json.loads(self._cache_path.read_text())
        self._real_rerank = hs.rerank
        hs.rerank = self._cached_rerank

    def _cached_rerank(self, query: str, passages: list[str]):
        keys = [hashlib.sha1(f"{query}\x00{p}".encode()).hexdigest() for p in passages]
        missing = [i for i, k in enumerate(keys) if k not in self._rr]
        if missing:
            scores = self._real_rerank(query, [passages[i] for i in missing])
            if scores is None:
                return None
            for i, s in zip(missing, scores, strict=True):
                self._rr[keys[i]] = s
        return [self._rr[k] for k in keys]

    def save_cache(self) -> None:
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._cache_path.write_text(json.dumps(self._rr))

    def candidates(self, q: Question, t: Trial) -> list:
        key = (q.qid, t.candidates, t.k1, t.b)
        if key not in self._cands:
            from app.core.config import settings
            old = (settings.bm25_k1, settings.bm25_b)
            settings.bm25_k1, settings.bm25_b = t.k1, t.b
            try:
                got = self.hs.retrieve_candidates(
                    self.db, user_id=EVAL_USER_ID, query_text=q.question,
                    query_embedding=self.qvec[q.qid], candidates=t.candidates)
            finally:
                settings.bm25_k1, settings.bm25_b = old
                self.db.rollback()
            self._cands[key] = got
        return self._cands[key]

    def rank(self, q: Question, t: Trial) -> list:
        """The final ranking for one question under the trial's settings."""
        # fresh copies: fuse/apply_rerank write scores onto the objects
        cands = [replace(c) for c in self.candidates(q, t)]
        ranked = self.hs.fuse(cands, k=t.rrf_k)
        ranked = self.hs.apply_rerank(q.question, ranked, candidates=t.rerank_n)
        if t.min_score is not None:
            ranked = [c for c in ranked if c.rerank_score is None or c.score >= t.min_score]
        if t.per_doc_cap is not None:
            seen: dict = defaultdict(int)
            kept = []
            for c in ranked:
                if seen[c.document_id] < t.per_doc_cap:
                    seen[c.document_id] += 1
                    kept.append(c)
            ranked = kept
        return ranked


# ------------------------------------------------------------------- scoring

def run_trial(engine: Engine, t: Trial) -> dict:
    """Per-question metrics at k=5 (the target's k) and, if top_k differs, at top_k."""
    from eval.metrics import score

    per_q = {}
    for q in engine.questions:
        if not q.evidence:
            continue
        assert q.split == "dev"
        ids = [str(c.chunk_id) for c in engine.rank(q, t)][:max(10, t.top_k)]
        m = score(q, ids, 5)
        row = {"type": q.type, "recall": m["context_recall"], "hit5": m["hit@5"],
               "precision": m["context_precision"], "mrr10": m["mrr@10"], "ndcg10": m["ndcg@10"]}
        if t.top_k != 5:
            mk = score(q, ids, t.top_k)
            row.update(recall_k=mk["context_recall"], hit_k=mk[f"hit@{t.top_k}"],
                       precision_k=mk["context_precision"])
        per_q[q.qid] = row
    engine.save_cache()
    return per_q


def mean_of(per_q: dict, key: str) -> float:
    return statistics.mean(r[key] for r in per_q.values())


def paired_ci(a: dict, b: dict, key: str) -> tuple[float, float, float]:
    """mean difference a-b over the same questions, with its 95% bootstrap CI."""
    from eval.metrics import bootstrap_ci
    diffs = [a[q][key] - b[q][key] for q in a]
    lo, hi = bootstrap_ci(diffs, seed=BOOTSTRAP_SEED)
    return statistics.mean(diffs), lo, hi


def decide(per_q: dict, base: dict | None) -> str:
    """Judged on recall@5 and hit@5 (the owner's target metrics), whatever top_k is."""
    if base is None:
        return "baseline"
    dr = paired_ci(per_q, base, "recall")[0]
    dh = paired_ci(per_q, base, "hit5")[0]
    if dr <= -MIN_SIGNAL or dh <= -MIN_SIGNAL:
        return "reject: worse"
    if dr >= MIN_SIGNAL or dh >= MIN_SIGNAL:
        return "candidate: gain of at least one point on recall or hit@5"
    return "reject: no signal (change under one point)"


def category_deltas(per_q: dict, base: dict) -> dict:
    out = {}
    for typ in sorted({r["type"] for r in per_q.values()}):
        qs = [q for q, r in per_q.items() if r["type"] == typ]
        out[typ] = {"n": len(qs),
                    "d_recall": round(statistics.mean(per_q[q]["recall"] - base[q]["recall"]
                                                      for q in qs), 4),
                    "d_hit5": round(statistics.mean(per_q[q]["hit5"] - base[q]["hit5"]
                                                    for q in qs), 4)}
    return out


def load_ledger() -> list[dict]:
    return json.loads(LEDGER_JSON.read_text()) if LEDGER_JSON.exists() else []


def record(name: str, t: Trial, per_q: dict, note: str) -> dict:
    ledger = load_ledger()
    if any(r["name"] == name for r in ledger):
        raise SystemExit(f"trial name {name!r} is already in the ledger (trials are never replaced)")
    base = next((r["per_question"] for r in ledger if r["name"] == "baseline"), None)
    if base is None and name != "baseline":
        raise SystemExit("run the trial named 'baseline' first")
    rec = {
        "id": len(ledger) + 1, "name": name, "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "split": "dev", "n_answerable": len(per_q), "bootstrap_seed": BOOTSTRAP_SEED,
        "retrieval_seed": "none (deterministic: no sampling in retrieval or re-ranking)",
        "settings": asdict(t), "changed": t.diff(),
        "metrics": {"recall": mean_of(per_q, "recall"), "hit5": mean_of(per_q, "hit5"),
                    "precision": mean_of(per_q, "precision"), "mrr10": mean_of(per_q, "mrr10"),
                    "ndcg10": mean_of(per_q, "ndcg10")},
        "decision": decide(per_q, base), "note": note, "per_question": per_q,
    }
    if t.top_k != 5:
        rec["metrics"].update(recall_k=mean_of(per_q, "recall_k"), hit_k=mean_of(per_q, "hit_k"),
                              precision_k=mean_of(per_q, "precision_k"))
    if base is not None:
        rec["vs_baseline"] = {}
        for key in ("recall", "hit5", "precision", "mrr10", "ndcg10"):
            d, lo, hi = paired_ci(per_q, base, key)
            rec["vs_baseline"][key] = {"delta": d, "ci95": [lo, hi]}
        rec["vs_baseline"]["questions_better"] = sum(
            per_q[q]["recall"] > base[q]["recall"] + 1e-9 for q in per_q)
        rec["vs_baseline"]["questions_worse"] = sum(
            per_q[q]["recall"] < base[q]["recall"] - 1e-9 for q in per_q)
        rec["vs_baseline"]["by_type"] = category_deltas(per_q, base)
    ledger.append(rec)
    LEDGER_JSON.write_text(json.dumps(ledger, indent=1))
    render()
    return rec


# ----------------------------------------------------------------- rendering

HEADER = """# Tuning ledger (dev split only)

Every trial is one row; trials are never deleted or edited (`tuning_ledger.json`
holds the full records, including each question's scores). Generated by
`python -m eval.tune`; the part below the marker is written by hand.

- **Data:** the 50 dev questions (46 answerable, the 4 unanswerable ones are not
  scored). No test-split question is parsed, scored or logged: the tuner calls
  `load_questions("dev")` (which skips other-split lines before decoding them)
  and asserts it, and `eval.run` refuses `--split test` without `--final`.
- **Metrics** are at k = 5 over the 5 chunks the LLM receives (recall, hit@5,
  precision@5) and over the top 10 (MRR, nDCG), as in the main evaluation. For a
  trial with `top_k` other than 5 the extra columns `recall@k`/`hit@k` use that k.
- **Delta columns** are paired differences against the baseline trial with a 95%
  percentile-bootstrap interval (5,000 resamples, seed 0, over the 46 questions).
  Retrieval itself has no randomness, so a trial is exactly repeatable.
- **Decision rule:** a change under one point (0.01) on both recall and hit@5 is
  not a signal; a drop of one point or more on either is rejected. One question is
  worth 0.022 of hit@5 and about 0.02 of recall at n = 46.
- **better/worse** counts questions whose recall went up/down against the baseline.
"""


def fmt_delta(d: dict) -> str:
    return f"{d['delta']:+.3f} [{d['ci95'][0]:+.3f}, {d['ci95'][1]:+.3f}]"


def render() -> None:
    ledger = load_ledger()
    keep = ""
    if LEDGER_MD.exists():
        text = LEDGER_MD.read_text()
        if SUMMARY_MARKER in text:
            keep = text.split(SUMMARY_MARKER, 1)[1]
    lines = [HEADER, "| # | name | changed settings | recall | d recall [CI] | hit@5 | "
             "d hit@5 [CI] | P@5 | MRR@10 | nDCG@10 | better/worse | date | decision |",
             "|" + "---|" * 13]
    for r in ledger:
        m, v = r["metrics"], r.get("vs_baseline")
        changed = ", ".join(f"{k}={val}" for k, val in r["changed"].items()) or "(defaults)"
        extra = ""
        if "recall_k" in m:
            extra = f" (@{r['settings']['top_k']}: recall {m['recall_k']:.3f}, hit {m['hit_k']:.3f})"
        lines.append(
            f"| {r['id']} | {r['name']} | {changed}{extra} | {m['recall']:.3f} | "
            f"{fmt_delta(v['recall']) if v else '-'} | {m['hit5']:.3f} | "
            f"{fmt_delta(v['hit5']) if v else '-'} | {m['precision']:.3f} | {m['mrr10']:.3f} | "
            f"{m['ndcg10']:.3f} | "
            f"{(str(v['questions_better']) + '/' + str(v['questions_worse'])) if v else '-'} | "
            f"{r['date'][:10]} | {r['decision']}{'. ' + r['note'] if r['note'] else ''} |")
    LEDGER_MD.write_text("\n".join(lines) + "\n\n" + SUMMARY_MARKER + (keep or "\n"))


def do_trial(engine: Engine, name: str, settings: list[str], note: str) -> None:
    t = parse_settings(settings)
    rec = record(name, t, run_trial(engine, t), note)
    m = rec["metrics"]
    print(f"#{rec['id']} {name} {t.diff() or '(defaults)'} recall {m['recall']:.4f} "
          f"hit@5 {m['hit5']:.4f} P {m['precision']:.4f} MRR {m['mrr10']:.4f} "
          f"nDCG {m['ndcg10']:.4f} -> {rec['decision']}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="one trial")
    r.add_argument("name")
    r.add_argument("settings", nargs="*")
    r.add_argument("--note", default="")
    b = sub.add_parser("batch", help="many trials; one line each: NAME key=value ... [# note]")
    b.add_argument("file")
    sub.add_parser("render")
    args = ap.parse_args(argv)
    if args.cmd == "render":
        render()
    elif args.cmd == "run":
        do_trial(Engine(), args.name, args.settings, args.note)
    else:
        engine = Engine()
        for line in Path(args.file).read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                spec, _, note = line.partition("#")
                name, *settings = spec.split()
                do_trial(engine, name, settings, note.strip())


if __name__ == "__main__":
    main()
