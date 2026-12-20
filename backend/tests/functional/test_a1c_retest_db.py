"""Independent retest, batch A1c: tries to break the fixes for T-A1b-07 (deeply nested
JSONB raises RecursionError) and T-A1b-08 (retry of an undecodable failed row) on a
real Postgres. New defects are `xfail(strict=True)` with their T-A1c id
(docs/REQUIREMENTS.md), so the test turns red once the defect is fixed.

Where Python's JSON decoder gives up depends on the version: about 1,000 levels on
3.11 (the Docker image and CI), about 10,000 on 3.13. Postgres 16 refuses about 20,000.
"""
import asyncio
import os
import threading
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.functional import test_a1b_retest_db as a1b

# Reuse the A1b retest fixtures and helpers (fixtures are found by module attribute name).
client = a1b.client
users = a1b.users
session_factory = a1b.session_factory
HUGE, TEXT, _auth, _exists, _insert = a1b.HUGE, a1b.TEXT, a1b._auth, a1b._exists, a1b._insert

pytestmark = [
    pytest.mark.functional,
    pytest.mark.skipif(os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
                       reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run."),
]


def _deep(levels: int) -> str:
    return "[" * levels + "]" * levels


def _row(session_factory, doc_id):
    with session_factory() as db:
        return db.execute(
            text(
                "SELECT status, md5(doc_metadata::text) AS h, raw_text, "
                "doc_metadata->'ingest'->>'code' AS code, "
                "(SELECT count(*) FROM document_chunks c WHERE c.document_id = d.id) AS chunks "
                "FROM documents d WHERE id = :i"
            ),
            {"i": doc_id},
        ).one()


def _add_chunks(session_factory, doc_id, user_id, n=3):
    vec = "[" + ",".join(["0.1"] * 384) + "]"
    with session_factory() as db:
        for i in range(n):
            db.execute(
                text(
                    "INSERT INTO document_chunks (id, document_id, user_id, case_id, chunk_index, "
                    "content, embedding, chunk_metadata) VALUES (gen_random_uuid(), :d, :u, 'C-1', "
                    ":i, :c, CAST(:v AS vector), '{}'::jsonb)"
                ),
                {"d": doc_id, "u": user_id, "i": i, "c": f"old chunk {i}", "v": vec},
            )
        db.execute(text("UPDATE documents SET chunk_count = :n WHERE id = :d"), {"n": n, "d": doc_id})
        db.commit()


# --- T-A1b-07: depth sweep ----------------------------------------------------------

@pytest.mark.parametrize("levels", [900, 1000, 1100, 10000])
def test_list_get_delete_survive_any_nesting_depth(client, users, session_factory, levels):
    uid = users()
    _insert(session_factory, uid, "ready")
    bad = _insert(session_factory, uid, "ready", meta=f'{{"x": {_deep(levels)}}}')
    listed = client.get("/api/documents", headers=_auth(uid))
    assert listed.status_code == 200
    assert str(bad) in {d["id"] for d in listed.json()}
    assert client.get(f"/api/documents/{bad}", headers=_auth(uid)).status_code == 200
    assert client.delete(f"/api/documents/{bad}", headers=_auth(uid)).status_code == 204
    assert not _exists(session_factory, bad)


def test_postgres_refuses_20000_levels_so_such_a_row_cannot_exist(users, session_factory):
    uid = users()
    with pytest.raises(Exception, match="stack depth limit exceeded"):
        _insert(session_factory, uid, "ready", meta=f'{{"x": {_deep(20000)}}}')


@pytest.mark.parametrize("levels", [1100, 10000])
def test_deep_extraction_report_is_dropped_not_a_500(client, users, session_factory, levels):
    uid = users()
    meta = f'{{"extraction": {{"page_count": 1, "deep": {_deep(levels)}}}}}'
    _insert(session_factory, uid, "ready", meta=meta)
    resp = client.get("/api/documents", headers=_auth(uid))
    assert resp.status_code == 200
    assert resp.json()[0]["extraction"] is None


@pytest.mark.parametrize("levels", [900, 1100, 10000])
def test_worker_and_sweeper_fail_a_deep_pending_row_as_corrupt(users, session_factory, levels):
    from app.workers import ingest_worker as w
    from app.workers.requeue import sweep_once

    uid = users()
    by_worker = _insert(session_factory, uid, "pending", meta=f'{{"x": {_deep(levels)}}}')
    # Never escapes and never stays pending: either decoded (3.13 at 1,100) or failed as corrupt.
    outcome = w.process_document(by_worker)
    row = _row(session_factory, by_worker)
    assert (outcome, row.status, row.code) in {("failed", "failed", "corrupt"), ("ingested", "ready", None)}

    by_sweeper = _insert(session_factory, uid, "pending", meta=f'{{"x": {_deep(levels)}}}', age="1 day")
    published: list = []

    async def publish(msg):
        published.append(msg)

    asyncio.run(sweep_once(publish=publish))
    row = _row(session_factory, by_sweeper)
    queued = str(by_sweeper) in {m["document_id"] for m in published}
    # undecodable: failed as corrupt, not queued; decodable: queued again, still pending
    assert ((row.status, row.code), queued) in {(("failed", "corrupt"), False), (("pending", None), True)}


# --- T-A1b-08: retry of an undecodable row ------------------------------------------

CORRUPT_FAILED = f'{{"x": {_deep(10000)}, "ingest": {{"code": "corrupt", "exhausted": true}}}}'


def test_retry_of_another_users_corrupt_row_is_404_and_untouched(client, users, session_factory):
    alice, bob = users(), users()
    bob_bad = _insert(session_factory, bob, "failed", meta=CORRUPT_FAILED)
    before = _row(session_factory, bob_bad)
    assert client.post(f"/api/documents/{bob_bad}/retry", headers=_auth(alice)).status_code == 404
    assert _row(session_factory, bob_bad) == before


@pytest.mark.parametrize("status", ["pending", "processing", "ready"])
def test_retry_of_a_non_failed_corrupt_row_is_409_and_untouched(client, users, session_factory, status):
    uid = users()
    doc = _insert(session_factory, uid, status, meta=f'{{"n": {HUGE}}}')
    before = _row(session_factory, doc)
    resp = client.post(f"/api/documents/{doc}/retry", headers=_auth(uid))
    assert resp.status_code == 409
    assert status in resp.json()["detail"]
    assert _row(session_factory, doc) == before


def test_retry_of_a_missing_row_is_404(client, users):
    uid = users()
    assert client.post(f"/api/documents/{uuid.uuid4()}/retry",
                       headers=_auth(uid)).status_code == 404


def test_retry_resets_metadata_but_keeps_raw_text_and_chunks(client, users, session_factory):
    uid = users()
    doc = _insert(session_factory, uid, "failed", meta=CORRUPT_FAILED)
    _add_chunks(session_factory, doc, uid)
    resp = client.post(f"/api/documents/{doc}/retry", headers=_auth(uid))
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending" and body["failure_reason"] is None
    with session_factory() as db:
        status, meta, raw, chunks = db.execute(
            text("SELECT status, doc_metadata, raw_text, (SELECT count(*) FROM document_chunks "
                 "WHERE document_id = :i) FROM documents WHERE id = :i"), {"i": doc}
        ).one()
    assert (status, meta, raw, chunks) == ("pending", {}, TEXT, 3)


def test_retry_then_real_worker_ingest_reaches_ready(client, users, session_factory):
    """Full path with the real local embedder (fastembed, all-MiniLM-L6-v2)."""
    from app.workers import ingest_worker as w

    uid = users()
    doc = _insert(session_factory, uid, "failed", meta=CORRUPT_FAILED)
    _add_chunks(session_factory, doc, uid)
    assert client.post(f"/api/documents/{doc}/retry", headers=_auth(uid)).status_code == 200
    assert w.process_document(doc) == "ingested"
    with session_factory() as db:
        status, n, contents = db.execute(
            text("SELECT d.status, d.chunk_count, array_agg(c.content) FROM documents d "
                 "JOIN document_chunks c ON c.document_id = d.id WHERE d.id = :i "
                 "GROUP BY d.status, d.chunk_count"), {"i": doc}
        ).one()
    assert status == "ready" and n == len(contents) >= 1
    assert not any(c.startswith("old chunk") for c in contents)  # replaced, not appended
    got = client.get(f"/api/documents/{doc}", headers=_auth(uid)).json()
    assert got["status"] == "ready" and got["failure_reason"] is None


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A1c-1: retry of a corrupt row discards a still-valid extraction report")
def test_retry_keeps_a_valid_extraction_report(client, users, session_factory):
    uid = users()
    meta = (f'{{"n": {HUGE}, "ingest": {{"code": "corrupt"}}, '
            f'"extraction": {{"page_count": 3, "text_page_count": 2, "scanned_pages": [2]}}}}')
    doc = _insert(session_factory, uid, "failed", meta=meta)
    (before,) = client.get("/api/documents", headers=_auth(uid)).json()
    assert before["extraction"]["scanned_pages"] == [2]  # shown before the retry
    after = client.post(f"/api/documents/{doc}/retry", headers=_auth(uid)).json()
    assert after["extraction"] is not None and after["extraction"]["scanned_pages"] == [2]


def _race_two_retries(monkeypatch, session_factory, uid, doc):
    """Both requests read the status before either writes (forced with a barrier)."""
    from app.api.routes import documents as routes
    from app.main import create_app
    from app.queue.rabbitmq import rabbitmq

    published: list = []

    async def _publish(msg):
        published.append(msg)

    async def _noop(*_a, **_k):
        return None

    monkeypatch.setattr(rabbitmq, "connect", _noop)
    monkeypatch.setattr(rabbitmq, "close", _noop)
    monkeypatch.setattr(rabbitmq, "publish", _publish)
    barrier = threading.Barrier(2, timeout=10)
    real_update = routes.update

    def gated_update(*a, **k):
        barrier.wait()
        return real_update(*a, **k)

    monkeypatch.setattr(routes, "update", gated_update)
    codes: list[int] = []

    def go():
        with TestClient(create_app(), raise_server_exceptions=False) as c:
            codes.append(c.post(f"/api/documents/{doc}/retry", headers=_auth(uid)).status_code)

    threads = [threading.Thread(target=go) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    return sorted(codes), published


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A1c-2: two concurrent retries of a corrupt row both succeed and both queue")
def test_double_retry_race_accepts_only_one(monkeypatch, users, session_factory):
    uid = users()
    doc = _insert(session_factory, uid, "failed", meta=CORRUPT_FAILED)
    codes, published = _race_two_retries(monkeypatch, session_factory, uid, doc)
    assert len(codes) == 2
    assert codes == [200, 409]
    assert len(published) == 1
