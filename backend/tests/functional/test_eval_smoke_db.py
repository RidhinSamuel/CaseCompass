"""Functional: the evaluation harness end to end on real Postgres + pgvector (CC-111).

Ingests a 3-document subset with a fake hashing embedder (no model download), runs the
variants that need no cross-encoder (v1 dense, v2 BM25, v3 RRF) on the dev split, and
checks each completes with sane scores and writes its result file. The eval user's rows
are deleted afterwards.
"""
import hashlib
import json
import os
import re

import pytest
from sqlalchemy import text

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]

DOCS = "meera_raghavan,cap_03,cap_04"


def _embed(s: str) -> list[float]:
    v = [0.0] * 384
    for w in re.findall(r"[a-z0-9]+", s.lower()):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 384] += 1.0
    norm = sum(x * x for x in v) ** 0.5 or 1.0
    return [x / norm for x in v]


@pytest.fixture()
def harness(monkeypatch, tmp_path):
    monkeypatch.setenv("EVAL_DATABASE_URL", os.environ["DATABASE_URL"])
    import eval.ingest as ingest
    import eval.run as run
    from eval.common import EVAL_USER_ID

    monkeypatch.setattr(ingest, "embed_texts", lambda texts: [_embed(t) for t in texts])
    monkeypatch.setattr(run, "embed_query", _embed)
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    yield ingest, run
    from sqlalchemy import create_engine
    with create_engine(os.environ["DATABASE_URL"]).begin() as c:
        c.execute(text("DELETE FROM documents WHERE user_id = :u"), {"u": EVAL_USER_ID})
        c.execute(text("DELETE FROM users WHERE id = :u"), {"u": EVAL_USER_ID})


def test_harness_runs_on_a_three_document_subset(harness, tmp_path):
    ingest, run = harness
    ingest.main(["--docs", DOCS])
    summaries = {}
    for variant in ("v1", "v2", "v3"):
        summaries[variant] = run.main(["--variant", variant, "--split", "dev",
                                       "--docs", DOCS, "--out", f"{variant}_smoke.json"])
        out = json.loads((tmp_path / f"{variant}_smoke.json").read_text())
        assert out["split"] == "dev" and out["n_answerable"] >= 5
        assert {r["split"] for r in out["questions"]} == {"dev"}
        for r in out["questions"]:
            if "context_recall" in r:
                assert 0.0 <= r["context_recall"] <= 1.0 and len(r["retrieved"]) <= 10
    # keyword search finds named parties and amounts in a three-document corpus
    assert summaries["v2"]["hit@5"] > 0.5
    assert summaries["v3"]["hit@5"] > 0.5


def test_a_test_split_run_is_refused_without_final(harness):
    _, run = harness
    with pytest.raises(SystemExit):
        run.main(["--variant", "v3", "--split", "test", "--docs", DOCS])
    with pytest.raises(SystemExit):
        run.main(["--variant", "v3", "--split", "all", "--docs", DOCS])
