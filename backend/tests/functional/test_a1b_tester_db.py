"""Independent tester, batch A1b: adversarial tests of the sweeper, worker and document
API on a real Postgres. Open defects are `xfail(strict=True)` with their T-A1b id.
"""
import asyncio
import os
import threading
import time
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]

TEXT = "|".join(f"Paragraph {i} about liquidated damages and delay." for i in range(5))


@pytest.fixture()
def session_factory():
    from app.db.session import SessionLocal

    return SessionLocal


@pytest.fixture()
def user_id(session_factory):
    uid = uuid.uuid4()
    with session_factory() as db:
        db.execute(
            text("INSERT INTO users (id, email, hashed_password, is_active) VALUES (:i, :e, 'x', true)"),
            {"i": uid, "e": f"{uid}@example.test"},
        )
        db.commit()
    yield uid
    with session_factory() as db:
        db.execute(text("DELETE FROM users WHERE id = :i"), {"i": uid})
        db.commit()


@pytest.fixture()
def make_doc(session_factory, user_id):
    def _make(status="pending", meta="{}", age="0 seconds"):
        doc_id = uuid.uuid4()
        with session_factory() as db:
            db.execute(
                text(
                    "INSERT INTO documents (id, user_id, case_id, title, raw_text, status, chunk_count, "
                    "doc_metadata, updated_at) VALUES (:d, :u, 'C-1', 't', :r, :s, 0, CAST(:m AS jsonb), "
                    "now() - CAST(:a AS interval))"
                ),
                {"d": doc_id, "u": user_id, "r": TEXT, "s": status, "m": meta, "a": age},
            )
            db.commit()
        return doc_id

    return _make


@pytest.fixture()
def fake_models(monkeypatch):
    from app.workers import ingest_worker as w

    monkeypatch.setattr(w, "chunk_text", lambda t: [p for p in t.split("|") if p.strip()])
    monkeypatch.setattr(w, "embed_texts", lambda ts: [[0.25] * 384 for _ in ts])
    return w


def _row(session_factory, doc_id):
    with session_factory() as db:
        return db.execute(
            text("SELECT status, (SELECT count(*) FROM document_chunks c WHERE c.document_id = d.id), "
                 "d.doc_metadata->'ingest'->>'attempts' FROM documents d WHERE id = :i"),
            {"i": doc_id},
        ).one()


def _sweep_concurrently(n_sweepers: int) -> list[str]:
    from app.workers.requeue import sweep_once

    published: list[str] = []
    lock = threading.Lock()
    barrier = threading.Barrier(n_sweepers)

    async def publish(msg):
        with lock:
            published.append(msg["document_id"])

    def run():
        barrier.wait()
        asyncio.run(sweep_once(publish=publish))

    threads = [threading.Thread(target=run) for _ in range(n_sweepers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    return published


def test_concurrent_sweepers_publish_each_stuck_document_once(make_doc):
    """FOR UPDATE SKIP LOCKED plus the re-check of the filter: no double publish."""
    for _round in range(3):
        mine = {str(make_doc("pending", age="1 day")) for _ in range(15)}
        mine |= {str(make_doc("processing", age="1 day")) for _ in range(15)}
        ours = [p for p in _sweep_concurrently(4) if p in mine]
        assert sorted(ours) == sorted(mine), "every stuck document published exactly once"


def test_heartbeat_after_a_sweeper_reset_does_not_revive_or_duplicate(
    fake_models, make_doc, session_factory, monkeypatch
):
    """Timer vs sweeper race: the sweeper resets a worker whose beats were missed; a late
    beat must not flip the document back, the stale worker must discard its result, and
    the re-published job must leave exactly one chunk set."""
    from app.workers.requeue import sweep_once

    doc_id = make_doc("pending")
    published = []

    async def publish(msg):
        published.append(msg["document_id"])

    def stale_embed(texts):
        with session_factory() as db:  # the worker's beats were missed for a day
            db.execute(text("UPDATE documents SET updated_at = now() - interval '1 day' WHERE id=:i"),
                       {"i": doc_id})
            db.commit()
        asyncio.run(sweep_once(publish=publish))
        fake_models._heartbeat(session_factory, doc_id)  # a late beat after the reset
        return [[0.25] * 384 for _ in texts]

    monkeypatch.setattr(fake_models, "embed_texts", stale_embed)
    assert fake_models.process_document(doc_id) == "skipped"
    assert str(doc_id) in published
    assert _row(session_factory, doc_id)[:2] == ("pending", 0)

    monkeypatch.setattr(fake_models, "embed_texts", lambda ts: [[0.25] * 384 for _ in ts])
    assert fake_models.process_document(doc_id) == "ingested"
    assert _row(session_factory, doc_id) == ("ready", 5, "2")


@pytest.mark.xfail(strict=True, reason="T-A1b-03: timer heartbeat has no upper bound; a hung embed is never recovered")
def test_a_hung_embedding_call_is_eventually_treated_as_stuck(fake_models, make_doc, session_factory, monkeypatch):
    from app.workers.requeue import _stuck_ids

    monkeypatch.setattr(fake_models.settings, "processing_timeout_seconds", 2)  # beat every 1 s
    doc_id = make_doc("pending")
    seen = []

    def hung_embed(texts):
        time.sleep(7.5)  # far beyond 3 x PROCESSING_TIMEOUT_SECONDS
        with session_factory() as db:
            seen.append(doc_id in set(_stuck_ids(db, datetime.now(UTC))))
        return [[0.25] * 384 for _ in texts]

    monkeypatch.setattr(fake_models, "embed_texts", hung_embed)
    fake_models.process_document(doc_id)
    assert seen == [True]


# --- T-A1b-02: rows the sweeper never repairs make the user's whole document list fail ----

@pytest.fixture()
def api(user_id, monkeypatch):
    from fastapi.testclient import TestClient

    from app.core.security import create_access_token
    from app.main import create_app
    from app.queue.rabbitmq import rabbitmq

    async def _noop(*_a, **_k):
        return None

    monkeypatch.setattr(rabbitmq, "connect", _noop)
    monkeypatch.setattr(rabbitmq, "close", _noop)
    with TestClient(create_app(), raise_server_exceptions=False) as c:
        c.headers["Authorization"] = f"Bearer {create_access_token(str(user_id))}"
        yield c


@pytest.mark.xfail(strict=True, reason="T-A1b-02: undecodable/malformed rows outside the sweeper's reach")
@pytest.mark.parametrize(
    ("status", "meta"),
    [
        ("ready", '{"ingest": {"attempts": %s}}' % ("9" * 5000)),
        ("failed", '{"page_count": %s}' % ("9" * 5000)),
        ("ready", '{"extraction": [1]}'),
    ],
    ids=["ready-huge-attempts", "failed-huge-page-count", "ready-extraction-list"],
)
def test_one_bad_row_does_not_break_the_document_list(api, make_doc, status, meta):
    make_doc("ready")
    bad = make_doc(status, meta=meta)
    assert api.get("/api/documents").status_code == 200
    assert api.delete(f"/api/documents/{bad}").status_code == 204


def test_failed_document_reason_is_fixed_text_and_owner_only(api, make_doc, session_factory):
    secret = "OperationalError: password=hunter2 at /srv/app/worker.py\\nTraceback (most recent call last)"
    doc_id = make_doc("failed", meta=f'{{"ingest": {{"code": "timeout", "error": "{secret}"}}}}')
    body = api.get(f"/api/documents/{doc_id}").json()
    assert body["failure_reason"] == "Processing did not finish after several attempts. Try again."
    listed = api.get("/api/documents").text
    for leak in ("hunter2", "/srv/app", "Traceback", "OperationalError"):
        assert leak not in listed and leak not in str(body)

    from app.core.security import create_access_token

    other = uuid.uuid4()
    with session_factory() as db:
        db.execute(text("INSERT INTO users (id, email, hashed_password, is_active) VALUES (:i, :e, 'x', true)"),
                   {"i": other, "e": f"{other}@example.test"})
        db.commit()
    try:
        h = {"Authorization": f"Bearer {create_access_token(str(other))}"}
        assert api.get(f"/api/documents/{doc_id}", headers=h).status_code == 404
        assert all(d["id"] != str(doc_id) for d in api.get("/api/documents", headers=h).json())
    finally:
        with session_factory() as db:
            db.execute(text("DELETE FROM users WHERE id = :i"), {"i": other})
            db.commit()
