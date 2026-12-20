"""CC-061 / T-B1-2: every change to a user's documents bumps `users.docs_version` in the SAME
database transaction as the change (before the commit), and nothing here touches Redis."""
import uuid
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.db.session import get_db
from app.workers import ingest_worker as w
from tests.unit.test_document_actions import FakeDb as ActionsDb
from tests.unit.test_document_actions import _doc as action_doc
from tests.unit.test_documents_create import FakeDb as CreateDb
from tests.unit.test_ingest_worker import FakeSession, Store
from tests.unit.test_ingest_worker import _doc as worker_doc

pytestmark = pytest.mark.unit


@pytest.fixture()
def events(monkeypatch):
    log: list = []
    monkeypatch.setattr(
        documents_route, "bump_docs_version", lambda _db, uid: log.append(("bump", uid))
    )

    async def fake_publish(msg):
        log.append(("publish", msg))

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    return log


@pytest.fixture()
def me(app):
    user = SimpleNamespace(id=uuid.uuid4())
    app.dependency_overrides[get_current_user] = lambda: user
    yield user
    app.dependency_overrides.clear()


def test_creating_a_document_bumps_in_the_same_transaction_before_the_commit(
    client, app, me, events
):
    db = CreateDb()
    original = db.commit
    db.commit = lambda: (events.append(("commit", None)), original())[1]
    app.dependency_overrides[get_db] = lambda: db
    r = client.post("/api/documents", json={"title": "T", "raw_text": "hello", "case_id": "C"})
    assert r.status_code == 201
    assert [e[0] for e in events] == ["bump", "commit", "publish"]
    assert events[0] == ("bump", me.id)


def test_deleting_a_document_bumps_in_the_same_transaction_before_the_commit(
    client, app, me, events
):
    doc = action_doc("ready", user_id=me.id)
    db = ActionsDb([doc])
    db.commit = lambda: events.append(("commit", None))
    app.dependency_overrides[get_db] = lambda: db
    assert client.delete(f"/api/documents/{doc.id}").status_code == 204
    assert events == [("bump", me.id), ("commit", None)]


def test_deleting_someone_elses_or_a_missing_document_does_not_bump(client, app, me, events):
    other = action_doc("ready", user_id=uuid.uuid4())
    app.dependency_overrides[get_db] = lambda: ActionsDb([other])
    assert client.delete(f"/api/documents/{other.id}").status_code == 404
    assert client.delete(f"/api/documents/{uuid.uuid4()}").status_code == 404
    assert events == []


def test_retrying_a_failed_document_bumps_before_the_commit(client, app, me, events):
    doc = action_doc("failed", user_id=me.id)
    db = ActionsDb([doc])
    db.commit = lambda: events.append(("commit", None))
    app.dependency_overrides[get_db] = lambda: db
    assert client.post(f"/api/documents/{doc.id}/retry").status_code == 200
    assert [e[0] for e in events] == ["bump", "commit", "publish"]


def test_a_refused_retry_does_not_bump(client, app, me, events):
    doc = action_doc("ready", user_id=me.id)
    app.dependency_overrides[get_db] = lambda: ActionsDb([doc])
    assert client.post(f"/api/documents/{doc.id}/retry").status_code == 409
    assert events == []


def test_the_bump_is_an_increment_in_sql_not_a_read_modify_write():
    """Two concurrent uploads must both count: the statement is `docs_version = docs_version + 1`."""
    from sqlalchemy.dialects import postgresql

    from app.services.docs_version import bump_docs_version

    seen = []
    bump_docs_version(SimpleNamespace(execute=lambda stmt: seen.append(stmt)), uuid.uuid4())
    sql = str(seen[0].compile(dialect=postgresql.dialect()))
    assert "UPDATE users SET docs_version=(users.docs_version + %(docs_version_1)s)" in sql
    assert "WHERE users.id = %(id_1)s" in sql


# ---- the ingest worker --------------------------------------------------------------------


@pytest.fixture()
def worker(monkeypatch):
    monkeypatch.setattr(w, "chunk_text", lambda t: [p for p in t.split("|") if p.strip()])
    monkeypatch.setattr(w, "embed_texts", lambda texts: [[0.1] * 384 for _ in texts])

    def run(doc, **store_flags):
        store = Store(doc)
        for k, v in store_flags.items():
            setattr(store, k, v)
        result = w.process_document(doc.id, session_factory=lambda: FakeSession(store))
        return SimpleNamespace(result=result, bumps=store.bumps)

    return run


def test_finishing_ingestion_bumps_once_in_the_transaction_that_makes_it_searchable(worker):
    out = worker(worker_doc("one|two"))
    assert out.result == "ingested"
    assert len(out.bumps) == 1


@pytest.mark.parametrize("status", ["ready", "failed"])
def test_a_skipped_document_does_not_bump(worker, status):
    out = worker(worker_doc("one", status=status))
    assert out.result == "skipped" and out.bumps == []


def test_a_failed_ingestion_does_not_bump(worker, monkeypatch):
    monkeypatch.setattr(w, "embed_texts", lambda _t: (_ for _ in ()).throw(RuntimeError("boom")))
    out = worker(worker_doc("one|two"))
    assert out.result == "failed" and out.bumps == []


def test_a_document_deleted_during_processing_does_not_bump(worker):
    out = worker(worker_doc("one|two"), hide_after_first_get=True)
    assert out.result == "not_found" and out.bumps == []


def test_a_failed_commit_loses_the_bump_together_with_the_chunks(worker):
    """Same transaction: if the chunk write is rolled back, so is the version bump."""
    out = worker(worker_doc("one|two"), commit_error=RuntimeError("disk full"))
    assert out.result == "failed" and out.bumps == []


def test_ingestion_never_touches_redis(worker):
    """The version lives in Postgres: a dead Redis cannot make the worker lose an invalidation."""
    from app.core.redis_client import redis_gate
    from tests.redis_support import DeadRedis

    dead = DeadRedis()
    redis_gate.use_client(dead)
    out = worker(worker_doc("one|two"))
    assert out.result == "ingested" and len(out.bumps) == 1
    assert dead.calls == 0
