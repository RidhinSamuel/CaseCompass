"""CC-061: every change to a user's documents tells the query cache, after the commit."""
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
        documents_route.query_cache, "bump_docs_version", lambda uid: log.append(("bump", uid))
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


def test_creating_a_document_bumps_after_the_commit_and_before_queueing(client, app, me, events):
    db = CreateDb()
    original = db.commit
    db.commit = lambda: (events.append(("commit", None)), original())[1]
    app.dependency_overrides[get_db] = lambda: db
    r = client.post("/api/documents", json={"title": "T", "raw_text": "hello", "case_id": "C"})
    assert r.status_code == 201
    assert [e[0] for e in events] == ["commit", "bump", "publish"]
    assert events[1] == ("bump", me.id)


def test_deleting_a_document_bumps_after_the_commit(client, app, me, events):
    doc = action_doc("ready", user_id=me.id)
    db = ActionsDb([doc])
    db.commit = lambda: events.append(("commit", None))
    app.dependency_overrides[get_db] = lambda: db
    assert client.delete(f"/api/documents/{doc.id}").status_code == 204
    assert events == [("commit", None), ("bump", me.id)]


def test_deleting_someone_elses_or_a_missing_document_does_not_bump(client, app, me, events):
    other = action_doc("ready", user_id=uuid.uuid4())
    app.dependency_overrides[get_db] = lambda: ActionsDb([other])
    assert client.delete(f"/api/documents/{other.id}").status_code == 404
    assert client.delete(f"/api/documents/{uuid.uuid4()}").status_code == 404
    assert events == []


def test_retrying_a_failed_document_bumps(client, app, me, events):
    doc = action_doc("failed", user_id=me.id)
    app.dependency_overrides[get_db] = lambda: ActionsDb([doc])
    assert client.post(f"/api/documents/{doc.id}/retry").status_code == 200
    assert [e[0] for e in events] == ["bump", "publish"]


def test_a_refused_retry_does_not_bump(client, app, me, events):
    doc = action_doc("ready", user_id=me.id)
    app.dependency_overrides[get_db] = lambda: ActionsDb([doc])
    assert client.post(f"/api/documents/{doc.id}/retry").status_code == 409
    assert events == []


# ---- the ingest worker --------------------------------------------------------------------


@pytest.fixture()
def worker(monkeypatch):
    bumps: list = []
    monkeypatch.setattr(w, "chunk_text", lambda t: [p for p in t.split("|") if p.strip()])
    monkeypatch.setattr(w, "embed_texts", lambda texts: [[0.1] * 384 for _ in texts])
    monkeypatch.setattr(w.query_cache, "bump_docs_version", lambda uid: bumps.append(uid))

    def run(doc, **store_flags):
        store = Store(doc)
        for k, v in store_flags.items():
            setattr(store, k, v)
        return w.process_document(doc.id, session_factory=lambda: FakeSession(store))

    return SimpleNamespace(run=run, bumps=bumps)


def test_finishing_ingestion_bumps_the_owners_version(worker):
    doc = worker_doc("one|two")
    assert worker.run(doc) == "ingested"
    assert worker.bumps == [doc.user_id]


@pytest.mark.parametrize("status", ["ready", "failed"])
def test_a_skipped_document_does_not_bump(worker, status):
    assert worker.run(worker_doc("one", status=status)) == "skipped"
    assert worker.bumps == []


def test_a_failed_ingestion_does_not_bump(worker, monkeypatch):
    monkeypatch.setattr(w, "embed_texts", lambda _t: (_ for _ in ()).throw(RuntimeError("boom")))
    assert worker.run(worker_doc("one|two")) == "failed"
    assert worker.bumps == []


def test_a_document_deleted_during_processing_does_not_bump(worker):
    assert worker.run(worker_doc("one|two"), hide_after_first_get=True) == "not_found"
    assert worker.bumps == []


def test_a_broken_bump_never_fails_the_ingestion(worker, monkeypatch):
    """The real bump swallows Redis errors; prove the worker survives a dead Redis end to end."""
    from app.core.redis_client import redis_gate
    from app.services.cache import query_cache
    from tests.redis_support import DeadRedis

    monkeypatch.undo()  # drop the recording bump; use the real one against a dead Redis
    monkeypatch.setattr(w, "chunk_text", lambda t: t.split("|"))
    monkeypatch.setattr(w, "embed_texts", lambda texts: [[0.1] * 384 for _ in texts])
    redis_gate.use_client(DeadRedis())
    assert query_cache.enabled
    doc = worker_doc("one|two")
    store = Store(doc)
    assert w.process_document(doc.id, session_factory=lambda: FakeSession(store)) == "ingested"
    assert doc.status == "ready"
