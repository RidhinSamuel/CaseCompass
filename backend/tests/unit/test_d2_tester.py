"""D2 independent tester: defects found in CC-104 / CC-100 / CC-111 (strict xfail, T-D2-n).

Each test turns red in CI once its defect is fixed; then remove the marker.
See docs/REQUIREMENTS.md T-D2-n.
"""
import asyncio
import importlib.util
import json
import logging
from pathlib import Path

import pytest
import yaml

from app.core import observability as obs

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.xfail(strict=True, raises=OSError, reason="T-D2-1: a busy metrics port kills the worker")
def test_busy_metrics_port_does_not_stop_the_worker(monkeypatch):
    from app.workers import ingest_worker as w
    from app.workers import metrics_server

    def busy(host, port):
        raise OSError(98, "Address already in use")

    monkeypatch.setattr(w.settings, "worker_metrics_port", 9101)
    monkeypatch.setattr(metrics_server, "start_metrics_server", busy)

    async def no_consume(handler, prefetch=4, stop_event=None):
        return None

    async def no_beat(stop):
        return None

    async def no_close():
        return None

    monkeypatch.setattr(w.rabbitmq, "consume", no_consume)
    monkeypatch.setattr(w.rabbitmq, "close", no_close)
    monkeypatch.setattr(w, "heartbeat_forever", no_beat)
    monkeypatch.setattr(w.settings, "ingest_sweep_interval_seconds", 0)
    asyncio.run(w.main())  # must log the problem and carry on without metrics


@pytest.mark.xfail(strict=True, reason="T-D2-2: CI step fails once the final-run lock is committed")
def test_eval_smoke_does_not_forbid_a_committed_final_lock():
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    text = "\n".join(s.get("run", "") for s in ci["jobs"]["eval-smoke"]["steps"])
    assert "test ! -e eval/results/final_run.lock.json" not in text


@pytest.mark.xfail(strict=True, reason="T-D2-3: the checker accepts all-zero scores")
def test_eval_smoke_check_rejects_a_retriever_that_finds_nothing(tmp_path):
    spec = importlib.util.spec_from_file_location("eval_smoke_check", ROOT / "ci/eval_smoke_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    keys = ("context_precision", "context_recall", "hit@5", "mrr@10", "ndcg@10")
    rows = [{"qid": f"q{i}", "split": "dev", "retrieved": []} for i in range(9)]
    data = {"split": "dev", "n_answerable": 9, "questions": rows,
            "summary": {k: {"mean": 0.0} for k in keys}, "latency_ms": {"p50": 1.0}}
    path = tmp_path / "ci_smoke_broken.json"
    path.write_text(json.dumps(data))
    assert mod.check(path), "a run with hit@5 = 0 for every question must fail the smoke check"


@pytest.mark.xfail(strict=True, reason="T-D2-4: no socket timeout on the worker metrics listener")
def test_worker_metrics_handler_has_a_socket_timeout():
    from app.workers.metrics_server import _Handler

    assert _Handler.timeout is not None and _Handler.timeout > 0


@pytest.mark.xfail(strict=True, reason="T-D2-5: heartbeat timer thread logs without the job id")
def test_heartbeat_thread_log_lines_carry_the_job_id(monkeypatch):
    import uuid

    from app.workers import ingest_worker as w

    seen: list[str | None] = []

    class Grab(logging.Handler):
        def emit(self, record):
            if "processing deadline" in record.getMessage():
                seen.append(obs.job_id_var.get())

    h = Grab()
    logging.getLogger("app.workers.ingest_worker").addHandler(h)
    monkeypatch.setattr(w, "_max_processing_seconds", lambda: 0.0)
    token = obs.job_id_var.set("job-xyz")
    try:
        with w._HeartbeatTimer(lambda: None, uuid.uuid4()) as timer:
            timer._thread.join(timeout=3)
    finally:
        obs.job_id_var.reset(token)
        logging.getLogger("app.workers.ingest_worker").removeHandler(h)
    assert seen == ["job-xyz"]
