"""Independent tester, batch D4, real Postgres: the retry status guard under real parallelism
(T-A1c-2) and the SQL blank-id rule against the Python rule for every code point (T-B2-7/8)."""
import os
import threading
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.functional import test_a1b_retest_db as a1b
from tests.functional.test_a1c_retest_db import CORRUPT_FAILED

client = a1b.client
users = a1b.users
session_factory = a1b.session_factory
_auth, _insert = a1b._auth, a1b._insert

pytestmark = [
    pytest.mark.functional,
    pytest.mark.skipif(os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
                       reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run."),
]


def _status(session_factory, doc):
    with session_factory() as db:
        return db.execute(text("SELECT status, doc_metadata::text FROM documents WHERE id=:i"),
                          {"i": doc}).one()


def _parallel_retries(monkeypatch, uid, doc, n):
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
    codes: list[int] = []
    start = threading.Barrier(n, timeout=30)

    def go():
        with TestClient(create_app(), raise_server_exceptions=False) as c:
            start.wait()
            codes.append(c.post(f"/api/documents/{doc}/retry", headers=_auth(uid)).status_code)

    threads = [threading.Thread(target=go) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    return sorted(codes), published


def test_twelve_parallel_retries_of_a_corrupt_failed_row_publish_once(monkeypatch, users, session_factory):
    uid = users()
    doc = _insert(session_factory, uid, "failed", meta=CORRUPT_FAILED)
    codes, published = _parallel_retries(monkeypatch, uid, doc, 12)
    assert codes == [200] + [409] * 11
    assert len(published) == 1


def test_twelve_parallel_retries_of_a_decodable_failed_row_publish_once(monkeypatch, users, session_factory):
    uid = users()
    doc = _insert(session_factory, uid, "failed", meta='{"ingest": {"code": "error"}}')
    codes, published = _parallel_retries(monkeypatch, uid, doc, 12)
    assert codes == [200] + [409] * 11
    assert len(published) == 1


def test_a_worker_claim_between_the_read_and_the_update_wins(monkeypatch, client, users, session_factory):
    """The status read says `failed`; before the UPDATE a worker (or the sweeper) moves the row to
    `processing`: the retry must answer 409 and must not touch the row."""
    from app.api.routes import documents as routes

    uid = users()
    doc = _insert(session_factory, uid, "failed", meta=CORRUPT_FAILED)
    real = routes._safe_read_rows

    def read_then_claim(*a, **k):
        rows = real(*a, **k)
        with session_factory() as other:
            other.execute(text("UPDATE documents SET status='processing' WHERE id=:i"), {"i": doc})
            other.commit()
        return rows

    monkeypatch.setattr(routes, "_safe_read_rows", read_then_claim)
    before = _status(session_factory, doc)[1]
    r = client.post(f"/api/documents/{doc}/retry", headers=_auth(uid))
    assert r.status_code == 409, r.text
    status, meta = _status(session_factory, doc)
    assert status == "processing" and meta == before


ODD = [
    "\u0085", "\u2028", "\u2029", "\ufeff", "\u200b", "\u200e", "\u200f", "\u202a", "\u202e",
    "\u2066", "\u2069", "\u00ad", "\u180e", "\u061c", "\u00a0", "\u1680", "\u2000", "\u3000",
    "\u001c", "\u001f", "\t\n\r\x0b\x0c", " \u200b\ufeff ", "\U0001d173", "\U000e0001",
]
# U+3164, U+2800 and a lone U+0300 were listed as visible before T-D4-3; they show nothing, so
# they are blank now (see ODD_FILLERS).
VISIBLE = ["a", "0", "e\u0301", "-", "\u200bx", "x\u200b", "\U0001f600"]


def test_case_list_skips_blank_ids_and_keeps_visible_ones_on_odd_unicode(client, users, session_factory):
    uid = users()
    for cid in ODD + VISIBLE:
        with session_factory() as db:
            db.execute(
                text("INSERT INTO documents (id, user_id, case_id, title, raw_text, status, chunk_count, "
                     "doc_metadata) VALUES (:d, :u, :c, 't', 'x', 'ready', 0, '{}'::jsonb)"),
                {"d": uuid.uuid4(), "u": uid, "c": cid},
            )
            db.commit()
    listed = {c["case_id"] for c in client.get("/api/cases", headers=_auth(uid)).json()}
    assert listed == set(VISIBLE)


ODD_FILLERS = ["\u3164", "\u2800", "\u0300", "\ufe0f"]


def test_fillers_and_lone_combining_marks_are_no_cases(client, users, session_factory):
    uid = users()
    for cid in ODD_FILLERS:
        with session_factory() as db:
            db.execute(
                text("INSERT INTO documents (id, user_id, case_id, title, raw_text, status, chunk_count, "
                     "doc_metadata) VALUES (:d, :u, :c, 't', 'x', 'ready', 0, '{}'::jsonb)"),
                {"d": uuid.uuid4(), "u": uid, "c": cid},
            )
            db.commit()
    assert client.get("/api/cases", headers=_auth(uid)).json() == []
