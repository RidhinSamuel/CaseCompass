"""Ingest worker logic with a fake DB session and fake embedder (no Postgres, no model).

Covers CC-020 (happy path, failure, unknown id, bad message), CC-021 (idempotent
re-processing, skip when ready, delete during processing) and the attempt counting
used by CC-022/CC-023. Real-Postgres behaviour is in tests/functional/test_ingest_worker_db.py.
"""
import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError

from app.queue.rabbitmq import TransientError
from app.workers import ingest_worker as w

pytestmark = pytest.mark.unit

USER, CASE = uuid.uuid4(), "CASE-7"


class Store:
    def __init__(self, *docs):
        self.docs = {d.id: d for d in docs}
        self.chunks: list = []
        self.hide_after_first_get = False  # simulate delete between claim and write
        self.gets = 0
        self.commit_error: Exception | None = None


class FakeSession:
    def __init__(self, store):
        self.store = store

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, _model, doc_id, with_for_update=False):
        self.store.gets += 1
        if self.store.hide_after_first_get and self.store.gets > 1:
            return None
        return self.store.docs.get(doc_id)

    def execute(self, _stmt):  # the only statement the worker executes: delete this doc's chunks
        self.store.chunks.clear()

    def add_all(self, rows):
        self.store.chunks.extend(rows)

    def commit(self):
        if self.store.commit_error and self.store.chunks:
            raise self.store.commit_error

    def rollback(self):
        pass


def _doc(text="alpha beta", status="pending", meta=None):
    return SimpleNamespace(
        id=uuid.uuid4(), user_id=USER, case_id=CASE, source_filename="a.pdf",
        raw_text=text, status=status, chunk_count=0, doc_metadata=meta or {},
    )


@pytest.fixture()
def env(monkeypatch):
    calls = {"embed": 0}

    def fake_chunk(text):
        return [p for p in text.split("|") if p.strip()]

    def fake_embed(texts):
        calls["embed"] += 1
        return [[0.1] * 384 for _ in texts]

    monkeypatch.setattr(w, "chunk_text", fake_chunk)
    monkeypatch.setattr(w, "embed_texts", fake_embed)
    monkeypatch.setattr(w.settings, "max_ingest_attempts", 3)

    def run(store, doc):
        return w.process_document(doc.id, session_factory=lambda: FakeSession(store))

    return SimpleNamespace(calls=calls, run=run, monkeypatch=monkeypatch)


def test_happy_path_sets_ready_and_propagates_ownership(env):
    doc = _doc("one|two|three")
    store = Store(doc)
    assert env.run(store, doc) == "ingested"

    assert doc.status == "ready" and doc.chunk_count == 3
    assert [c.chunk_index for c in store.chunks] == [0, 1, 2]
    assert all(c.user_id == USER and c.case_id == CASE for c in store.chunks)
    assert all(len(c.embedding) == 384 for c in store.chunks)
    assert doc.doc_metadata["ingest"]["attempts"] == 1


def test_empty_text_becomes_ready_with_zero_chunks(env):
    doc = _doc("   ")
    store = Store(doc)
    assert env.run(store, doc) == "ingested"
    assert doc.status == "ready" and doc.chunk_count == 0 and store.chunks == []


def test_unknown_document_is_skipped_without_raising(env):
    store = Store()
    assert w.process_document(uuid.uuid4(), session_factory=lambda: FakeSession(store)) == "not_found"


def test_embedding_failure_marks_failed_with_reason_and_no_chunks(env):
    env.monkeypatch.setattr(w, "embed_texts", lambda _t: (_ for _ in ()).throw(RuntimeError("boom")))
    doc = _doc("one|two")
    store = Store(doc)

    assert env.run(store, doc) == "failed"
    assert doc.status == "failed" and store.chunks == []
    assert "boom" in doc.doc_metadata["ingest"]["error"]
    assert doc.doc_metadata["ingest"]["exhausted"] is True


def test_processing_twice_leaves_one_set_of_chunks(env):
    doc = _doc("one|two")
    store = Store(doc)
    env.run(store, doc)
    doc.status = "processing"  # redelivered after a crash that never recorded 'ready'
    env.run(store, doc)

    assert len(store.chunks) == 2 and doc.chunk_count == 2 and doc.status == "ready"


def test_ready_document_is_skipped_without_embedding(env):
    doc = _doc("one|two", status="ready")
    store = Store(doc)
    assert env.run(store, doc) == "skipped"
    assert env.calls["embed"] == 0 and store.chunks == []


def test_failed_document_is_not_reprocessed_until_retried(env):
    doc = _doc("one", status="failed")
    store = Store(doc)
    assert env.run(store, doc) == "skipped"
    assert env.calls["embed"] == 0


def test_document_deleted_during_processing_ends_cleanly_without_orphans(env):
    doc = _doc("one|two")
    store = Store(doc)
    store.hide_after_first_get = True  # row is gone when the worker goes to write chunks
    assert env.run(store, doc) == "not_found"
    assert store.chunks == []


def test_transient_error_is_raised_for_retry_and_document_stays_processing(env):
    env.monkeypatch.setattr(
        w, "embed_texts", lambda _t: (_ for _ in ()).throw(ConnectionError("model host down"))
    )
    doc = _doc("one")
    store = Store(doc)

    with pytest.raises(TransientError):
        env.run(store, doc)
    assert doc.status == "processing" and doc.doc_metadata["ingest"]["attempts"] == 1


def test_database_error_on_write_is_transient(env):
    doc = _doc("one")
    store = Store(doc)
    store.commit_error = OperationalError("INSERT", {}, Exception("server closed the connection"))
    with pytest.raises(TransientError):
        env.run(store, doc)


def test_transient_error_on_last_attempt_fails_the_document(env):
    env.monkeypatch.setattr(
        w, "embed_texts", lambda _t: (_ for _ in ()).throw(ConnectionError("still down"))
    )
    doc = _doc("one", meta={"ingest": {"attempts": 2}})
    store = Store(doc)

    assert env.run(store, doc) == "failed"
    assert doc.status == "failed"
    assert "after 3 attempts" in doc.doc_metadata["ingest"]["error"]


def test_attempts_already_exhausted_fails_without_embedding(env):
    doc = _doc("one", status="processing", meta={"ingest": {"attempts": 3}})
    store = Store(doc)

    assert env.run(store, doc) == "failed"
    assert env.calls["embed"] == 0
    assert doc.status == "failed" and "after 3 attempts" in doc.doc_metadata["ingest"]["error"]


def test_user_retry_of_exhausted_document_starts_a_fresh_attempt_count(env):
    # /retry flips failed -> pending but cannot reset the counter; the worker does.
    exhausted = {"ingest": {"attempts": 3, "error": "x", "exhausted": True}}
    doc = _doc("one|two", meta=exhausted)
    store = Store(doc)

    assert env.run(store, doc) == "ingested"
    assert doc.doc_metadata["ingest"] == {"attempts": 1}


async def test_handle_message_rejects_missing_or_bad_document_id():
    for payload in ({}, {"document_id": None}, {"document_id": "not-a-uuid"}, {"document_id": 5}):
        with pytest.raises(w.InvalidMessageError):
            await w.handle_message(payload)


async def test_handle_message_processes_the_document(monkeypatch):
    seen = []
    monkeypatch.setattr(w, "process_document", lambda doc_id: seen.append(doc_id) or "ingested")
    doc_id = uuid.uuid4()
    await w.handle_message({"document_id": str(doc_id)})
    assert seen == [doc_id]
