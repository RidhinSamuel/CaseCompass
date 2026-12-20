"""Independent retest, batch A1b: tries to break the fixes for T-A1b-01..06 on a real
Postgres. New defects found here are `xfail(strict=True)` with their T-A1b id
(docs/REQUIREMENTS.md), so the test turns red once the defect is fixed.
"""
import asyncio
import contextlib
import os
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
HUGE = "9" * 5000  # more digits than Python's int-from-string limit: decoding raises


@pytest.fixture()
def session_factory():
    from app.db.session import SessionLocal

    return SessionLocal


def _new_user(session_factory) -> uuid.UUID:
    uid = uuid.uuid4()
    with session_factory() as db:
        db.execute(
            text("INSERT INTO users (id, email, hashed_password, is_active) VALUES (:i, :e, 'x', true)"),
            {"i": uid, "e": f"{uid}@example.test"},
        )
        db.commit()
    return uid


@pytest.fixture()
def users(session_factory):
    made: list[uuid.UUID] = []

    def _make() -> uuid.UUID:
        made.append(_new_user(session_factory))
        return made[-1]

    yield _make
    with session_factory() as db:
        for uid in made:
            db.execute(text("DELETE FROM users WHERE id = :i"), {"i": uid})
        db.commit()


def _insert(session_factory, user_id, status="pending", meta="{}", age="0 seconds", title="t"):
    doc_id = uuid.uuid4()
    with session_factory() as db:
        db.execute(
            text(
                "INSERT INTO documents (id, user_id, case_id, title, raw_text, status, chunk_count, "
                "doc_metadata, updated_at) VALUES (:d, :u, 'C-1', :t, :r, :s, 0, CAST(:m AS jsonb), "
                "now() - CAST(:a AS interval))"
            ),
            {"d": doc_id, "u": user_id, "t": title, "r": TEXT, "s": status, "m": meta, "a": age},
        )
        db.commit()
    return doc_id


def _exists(session_factory, doc_id) -> bool:
    with session_factory() as db:
        return db.execute(text("SELECT 1 FROM documents WHERE id = :i"), {"i": doc_id}).first() is not None


@pytest.fixture()
def client(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.queue.rabbitmq import rabbitmq

    async def _noop(*_a, **_k):
        return None

    monkeypatch.setattr(rabbitmq, "connect", _noop)
    monkeypatch.setattr(rabbitmq, "close", _noop)
    monkeypatch.setattr(rabbitmq, "publish", _noop)
    with TestClient(create_app(), raise_server_exceptions=False) as c:
        yield c


def _auth(user_id) -> dict:
    from app.core.security import create_access_token

    return {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


# --- T-A1b-02 fallback: no cross-user exposure, no SQL via stored values -------------

def test_fallback_read_is_owner_only_for_list_get_and_delete(client, users, session_factory):
    alice, bob = users(), users()
    _insert(session_factory, alice, "ready", title="alice ok")
    alice_bad = _insert(session_factory, alice, "ready", meta=f'{{"page_count": {HUGE}}}', title="alice bad")
    bob_bad = _insert(session_factory, bob, "failed", meta=f'{{"x": {HUGE}, "ingest": {{"code": "timeout"}}}}',
                      title="bob secret title")
    bob_ok = _insert(session_factory, bob, "ready", title="bob ok")

    listed = client.get("/api/documents", headers=_auth(alice))
    assert listed.status_code == 200
    ids = {d["id"] for d in listed.json()}
    assert str(alice_bad) in ids
    assert str(bob_bad) not in ids and str(bob_ok) not in ids
    assert "bob" not in listed.text

    # get / delete of the other user's corrupt row: 404, row untouched
    assert client.get(f"/api/documents/{bob_bad}", headers=_auth(alice)).status_code == 404
    assert client.delete(f"/api/documents/{bob_bad}", headers=_auth(alice)).status_code == 404
    assert _exists(session_factory, bob_bad)

    # the owner sees the fixed failure sentence and can delete it
    got = client.get(f"/api/documents/{bob_bad}", headers=_auth(bob))
    assert got.status_code == 200
    assert got.json()["failure_reason"] == "Processing did not finish after several attempts. Try again."
    assert client.delete(f"/api/documents/{bob_bad}", headers=_auth(bob)).status_code == 204
    assert not _exists(session_factory, bob_bad)
    assert client.delete(f"/api/documents/{bob_bad}", headers=_auth(bob)).status_code == 404


def test_fallback_read_treats_stored_values_as_data(client, users, session_factory):
    uid = users()
    evil = "x'); DROP TABLE users; --"
    meta = (
        f'{{"n": {HUGE}, "ingest": {{"code": "{evil}"}}, '
        f'"extraction": {{"page_count": 1, "text_page_count": "\'; DELETE FROM documents; --"}}}}'
    )
    doc = _insert(session_factory, uid, "failed", meta=meta, title=evil)
    resp = client.get("/api/documents", headers=_auth(uid))
    assert resp.status_code == 200
    (row,) = resp.json()
    assert row["title"] == evil
    assert row["failure_reason"] == "Processing failed. Try again or re-upload the document."
    assert row["extraction"] is None  # malformed report dropped, not echoed
    assert "DELETE FROM" not in resp.text
    assert _exists(session_factory, doc)
    with session_factory() as db:
        assert db.execute(text("SELECT count(*) FROM users WHERE id = :i"), {"i": uid}).scalar() == 1


def test_fallback_keeps_a_valid_extraction_report(client, users, session_factory):
    uid = users()
    meta = f'{{"n": {HUGE}, "extraction": {{"page_count": 3, "text_page_count": 2, "scanned_pages": [2]}}}}'
    _insert(session_factory, uid, "ready", meta=meta)
    (row,) = client.get("/api/documents", headers=_auth(uid)).json()
    assert row["extraction"] is not None
    assert row["extraction"]["scanned_pages"] == [2]


DEEP = "[" * 10000 + "]" * 10000  # Postgres 16 stores it; Python's json.loads raises RecursionError


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A1b-07: deeply nested JSONB raises RecursionError, which is not caught")
def test_deeply_nested_metadata_does_not_break_the_list(client, users, session_factory):
    uid = users()
    _insert(session_factory, uid, "ready")
    bad = _insert(session_factory, uid, "ready", meta=f'{{"x": {DEEP}}}')
    assert client.get("/api/documents", headers=_auth(uid)).status_code == 200
    assert client.delete(f"/api/documents/{bad}", headers=_auth(uid)).status_code == 204


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A1b-07: a deeply nested pending row is never failed by the worker or sweeper")
def test_deeply_nested_pending_row_is_failed_not_left_pending(users, session_factory):
    from app.workers import ingest_worker as w
    from app.workers.requeue import sweep_once

    uid = users()
    doc = _insert(session_factory, uid, "pending", meta=f'{{"x": {DEEP}}}', age="1 day")
    with contextlib.suppress(RecursionError):  # today it escapes; the consumer dead-letters it
        w.process_document(doc)

    async def publish(_msg):
        return None

    asyncio.run(sweep_once(publish=publish))
    with session_factory() as db:
        status = db.execute(text("SELECT status FROM documents WHERE id=:i"), {"i": doc}).scalar()
    assert status == "failed"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="T-A1b-08: retry of an undecodable failed row returns 500")
def test_retry_of_an_undecodable_failed_row_is_not_a_500(client, users, session_factory):
    uid = users()
    doc = _insert(session_factory, uid, "failed", meta=f'{{"n": {HUGE}, "ingest": {{"code": "unreadable"}}}}')
    # the list shows it as failed, and the page offers Retry for failed documents
    assert client.get("/api/documents", headers=_auth(uid)).status_code == 200
    assert client.post(f"/api/documents/{doc}/retry", headers=_auth(uid)).status_code < 500


# --- T-A1b-03: hung embedding -> sweeper recovers -> user can retry -------------------

def test_hung_embedding_is_recovered_by_the_sweeper_and_can_be_retried(
    client, users, session_factory, monkeypatch
):
    from app.workers import ingest_worker as w
    from app.workers.requeue import sweep_once

    uid = users()
    monkeypatch.setattr(w.settings, "processing_timeout_seconds", 1)  # beat every 1 s
    monkeypatch.setattr(w.settings, "processing_max_seconds", 2)
    monkeypatch.setattr(w.settings, "max_ingest_attempts", 1)
    monkeypatch.setattr(w, "chunk_text", lambda t: [p for p in t.split("|") if p.strip()])
    doc_id = _insert(session_factory, uid, "pending")
    published: list[str] = []

    async def publish(msg):
        published.append(msg["document_id"])

    def hung_embed(texts):
        time.sleep(4.5)  # past the 2 s deadline plus the 1 s stale timeout
        asyncio.run(sweep_once(publish=publish, now=datetime.now(UTC)))
        return [[0.25] * 384 for _ in texts]

    monkeypatch.setattr(w, "embed_texts", hung_embed)
    assert w.process_document(doc_id) == "skipped"  # the stale worker discards its result
    with session_factory() as db:
        status, code = db.execute(
            text("SELECT status, doc_metadata->'ingest'->>'code' FROM documents WHERE id=:i"), {"i": doc_id}
        ).one()
    assert (status, code) == ("failed", "timeout")

    body = client.get(f"/api/documents/{doc_id}", headers=_auth(uid)).json()
    assert body["failure_reason"] == "Processing did not finish after several attempts. Try again."
    retried = client.post(f"/api/documents/{doc_id}/retry", headers=_auth(uid))
    assert retried.status_code == 200 and retried.json()["status"] == "pending"

    monkeypatch.setattr(w, "embed_texts", lambda ts: [[0.25] * 384 for _ in ts])
    monkeypatch.setattr(w.settings, "processing_max_seconds", 0)
    assert w.process_document(doc_id) == "ingested"


# --- T-A1b-05: an aborted sweep leaves the rest for the next one ---------------------

def test_sweep_aborted_by_a_db_outage_processes_the_rest_next_time(users, session_factory):
    from sqlalchemy.exc import OperationalError

    from app.workers.requeue import sweep_once

    uid = users()
    mine = [str(_insert(session_factory, uid, "pending", age="1 day")) for _ in range(6)]
    calls = {"n": 0}

    def flaky_factory():
        calls["n"] += 1
        if calls["n"] == 4:  # ids query + 2 rows ok, then the database goes away
            raise OperationalError("connect", {}, Exception("timeout"))
        return session_factory()

    published: list[str] = []

    async def publish(msg):
        published.append(msg["document_id"])

    asyncio.run(sweep_once(session_factory=flaky_factory, publish=publish))
    first = [p for p in published if p in mine]
    assert 1 <= len(first) < len(mine)  # aborted part-way, the done ones still published
    asyncio.run(sweep_once(publish=publish))
    assert sorted(p for p in published if p in mine) == sorted(mine)
