"""Independent tester, batch U1 (CC-091, CC-104, CC-111): defects T-U1-1, T-U1-4 and T-U1-6
as strict xfail tests (they fail today; remove the marker when the defect is fixed), plus two
regression tests that close mutation-test gaps in the eval metric tests (T-U1-5)."""
import math
import random
import statistics

import pytest

from app.core.logging import redact_secrets
from app.schemas.document import DocumentCreate
from eval.common import Question
from eval.metrics import bootstrap_ci, score
from tests.unit.test_d5_hygiene import user_path_hits

pytestmark = pytest.mark.unit


# --- T-U1-1: the user-path scan skips files it cannot decode as UTF-8 -----------------------

@pytest.mark.parametrize("encoding", ["utf-16", "latin-1"])
def test_user_path_scan_sees_paths_in_non_utf8_files(tmp_path, encoding):
    # Windows PowerShell's `>` writes UTF-16; an editor may save latin-1.
    (tmp_path / "settings.json").write_bytes(('{"c": "caf\xe9 C:/Users/bob/x.EXE"}').encode(encoding))
    assert user_path_hits(["settings.json"], tmp_path) == ["settings.json:1"]


@pytest.mark.parametrize("line", ["%USERPROFILE%\\bin\\tool.exe", "C:\\Documents and Settings\\bob\\x"])
def test_user_path_scan_flags_userprofile_and_documents_and_settings(tmp_path, line):
    (tmp_path / "a.txt").write_text(line)
    assert user_path_hits(["a.txt"], tmp_path) == ["a.txt:1"]


# --- T-U1-4: log redaction misses quoted values and some URL / header forms -----------------

SECRET = "Zx9-LEAKME-7"


@pytest.mark.parametrize("text", [
    f'password="{SECRET}"',
    f"password='{SECRET}'",
    f"password = \"{SECRET}\"",
    f"{{'email': 'a@b.c', 'password': '{SECRET}'}}",   # Python dict repr (a pydantic error shows this)
    f"redis://:{SECRET}@redis:6379/0",                  # the standard Redis URL has an empty user
    f"Authorization: Token {SECRET}",
    f"https://host/v1beta/models/m:generateContent?key={SECRET}",
])
def test_redaction_masks_the_secret(text):
    assert SECRET not in redact_secrets(text)


# --- T-U1-6: a whitespace-only paste is accepted and ends as a "ready" document, 0 chunks ---

def test_document_create_rejects_whitespace_only_text():
    with pytest.raises(ValueError):
        DocumentCreate(title="t", raw_text="   \n \t ")


# --- T-U1-5: mutation survivors in the eval metric tests (regression tests, not xfail) ------

def test_ndcg_ideal_is_capped_at_ten_relevant_chunks():
    """12 relevant chunks and the top 10 all relevant is a perfect ranking: nDCG@10 is 1.0.
    (Mutation: dropping `min(len(q.relevant), 10)` from the ideal gave 0.93 and survived.)"""
    ids = [f"c{i}" for i in range(12)]
    q = Question(qid="x", doc_id="d", question="q", reference_answer="a", evidence=["e"], type="exact")
    q.acceptable, q.relevant = [set(ids)], set(ids)
    s = score(q, ids[:10], 5)
    assert math.isclose(s["ndcg@10"], 1.0)


def test_bootstrap_interval_is_the_2_5_and_97_5_percentile():
    """The interval is the 2.5th and 97.5th percentile of 5000 resampled means. Recomputed
    here with the stdlib. (Mutation: upper index 0.95 instead of 0.975 survived.)"""
    values = [0.0, 0.0, 1.0, 0.5, 0.25, 1.0, 0.0, 0.75]
    rng = random.Random(3)
    means = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(5000))
    assert bootstrap_ci(values, n=5000, seed=3) == (means[125], means[4875])


# --- T-U1-3 (unit level; the DB test is tests/functional/test_u1_tester_db.py) ------------------

def test_out_path_refuses_to_replace_a_result_of_another_split(tmp_path, monkeypatch):
    import json

    from eval import run
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    (tmp_path / "v4.json").write_text(json.dumps({"split": "all"}))
    (tmp_path / "v4_dev.json").write_text(json.dumps({"split": "dev"}))
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        run.check_out_path("v4.json", "dev")
    with pytest.raises(SystemExit, match="plain file name"):
        run.check_out_path("../x.json", "dev")
    assert run.check_out_path("v4_dev.json", "dev") == tmp_path / "v4_dev.json"
    assert run.check_out_path("new.json", "dev") == tmp_path / "new.json"
    assert run.check_out_path(None, "dev") is None


# --- T-U1-4 more forms, T-U1-7 -----------------------------------------------------------------

def test_redaction_keeps_the_key_and_masks_only_the_value():
    out = redact_secrets("a password='p w' b Authorization: Token abc123 c redis://:pw@h/0 d ?key=k1&x=1")
    assert out == "a password='***' b Authorization: *** c redis://:***@h/0 d ?key=***&x=1"


def test_x_request_id_is_exposed_to_browsers():
    from fastapi.testclient import TestClient

    from app.main import app
    r = TestClient(app).options("/api/search", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "x-request-id"})
    assert "x-request-id" in r.headers.get("access-control-allow-headers", "").lower()
    r = TestClient(app).get("/health", headers={"Origin": "http://localhost:5173"})
    assert "X-Request-ID" in r.headers.get("access-control-expose-headers", "")


def test_clean_close_logs_info_not_connection_lost(caplog):
    import asyncio
    import logging

    from app.queue.rabbitmq import RabbitMQClient
    client = RabbitMQClient("amqp://x", "q")
    client._closing = True
    with caplog.at_level(logging.INFO):
        asyncio.run(client._on_connection_lost())
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
