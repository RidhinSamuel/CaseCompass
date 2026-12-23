"""Ingest worker logic with a fake DB session and fake embedder (no Postgres, no model).

Covers CC-020 (happy path, failure, unknown id, bad message), CC-021 (idempotent
re-processing, skip when ready, delete during processing) and the attempt counting
used by CC-022/CC-023. Real-Postgres behaviour is in tests/functional/test_ingest_worker_db.py.
"""
import uuid
from datetime import UTC, datetime, timedelta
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
        self.bumps: list = []  # committed documents-version bumps (T-B1-2)


class FakeSession:
    def __init__(self, store):
        self.store = store
        self._pending_bumps: list = []  # become `store.bumps` only if the transaction commits

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, _model, doc_id, with_for_update=False):
        self.store.gets += 1
        if self.store.hide_after_first_get and self.store.gets > 1:
            return None
        return self.store.docs.get(doc_id)

    def execute(self, stmt):
        """Two statements: delete this doc's chunks, and bump the owner's documents version."""
        if str(stmt).startswith("UPDATE users SET docs_version"):
            self._pending_bumps.append(stmt)
        else:
            self.store.chunks.clear()

    def add_all(self, rows):
        self.store.chunks.extend(rows)

    def commit(self):
        if self.store.commit_error and self.store.chunks:
            raise self.store.commit_error
        self.store.bumps.extend(self._pending_bumps)
        self._pending_bumps = []

    def rollback(self):
        self._pending_bumps = []


def _doc(text="alpha beta", status="pending", meta=None):
    return SimpleNamespace(
        id=uuid.uuid4(), user_id=USER, case_id=CASE, source_filename="a.pdf",
        raw_text=text, status=status, chunk_count=0, doc_metadata=meta or {},
        permissions="private", tags=[], source="upload",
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
    assert len(store.bumps) == 1  # the owner's documents version, in the same transaction


def test_blank_text_that_reaches_the_worker_fails_with_a_reason(env):
    """T-U1-6: the API rejects blank text (422), but a row stored earlier must not end `ready`
    with 0 chunks and count as `ingested`."""
    doc = _doc("   ")
    store = Store(doc)
    assert env.run(store, doc) == "failed"
    assert doc.status == "failed" and store.chunks == []
    assert "no text to index" in doc.doc_metadata["ingest"]["error"]


def test_invisible_only_text_that_reaches_the_worker_fails(env):
    """T-R3-3: zero-width characters chunk into one chunk, but nothing can match it."""
    doc = _doc("\u200b\ufeff")
    store = Store(doc)
    assert env.run(store, doc) == "failed"
    assert doc.status == "failed" and store.chunks == []


def test_control_character_only_text_that_reaches_the_worker_fails(env):
    """T-R4-1: \x01\x02 and \x7f draw nothing; the stored document must not end `ready`."""
    doc = _doc("\x01\x02\x7f")
    store = Store(doc)
    assert env.run(store, doc) == "failed"
    assert doc.status == "failed" and store.chunks == []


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
    doc.updated_at = datetime.now(UTC) - timedelta(days=1)  # the dead worker stopped touching it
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


def test_transient_error_is_raised_for_retry_and_document_is_released_to_pending(env):
    env.monkeypatch.setattr(
        w, "embed_texts", lambda _t: (_ for _ in ()).throw(ConnectionError("model host down"))
    )
    doc = _doc("one")
    store = Store(doc)

    with pytest.raises(TransientError):
        env.run(store, doc)
    assert doc.status == "pending" and doc.doc_metadata["ingest"]["attempts"] == 1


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


# --- hardening after independent testing (D1-D4, D6) ---------------------------------

BAD_INGEST = [
    {"attempts": "x"}, "str", 5, [1, 2], None, {"attempts": None}, {"attempts": [1]},
    {"attempts": -1000}, {"attempts": True}, {"attempts": 1.5},
]


@pytest.mark.parametrize("ingest", BAD_INGEST)
def test_garbage_ingest_metadata_counts_as_zero_attempts(env, ingest):
    doc = _doc("one|two", meta={"ingest": ingest, "page_count": 2})
    store = Store(doc)
    assert env.run(store, doc) == "ingested"
    assert doc.doc_metadata["ingest"] == {"attempts": 1}
    assert doc.doc_metadata["page_count"] == 2


def test_huge_attempts_value_is_treated_as_exhausted(env):
    doc = _doc("one", meta={"ingest": {"attempts": 10**30}})
    store = Store(doc)
    assert env.run(store, doc) == "failed"
    assert env.calls["embed"] == 0 and doc.status == "failed"


@pytest.mark.parametrize("where", ["claim", "failure"])
def test_database_outage_outside_the_write_phase_is_transient(env, where):
    doc = _doc("one")
    store = Store(doc)
    boom = OperationalError("SELECT", {}, Exception("connection refused"))

    class DownSession(FakeSession):
        def get(self, *a, **k):
            if where == "claim" or self.store.fail_now:
                raise boom
            return super().get(*a, **k)

    store.fail_now = False
    if where == "failure":
        def failing_embed(_t):
            store.fail_now = True
            raise RuntimeError("model broke")
        env.monkeypatch.setattr(w, "embed_texts", failing_embed)
    with pytest.raises(TransientError):
        w.process_document(doc.id, session_factory=lambda: DownSession(store))


def test_invalid_message_error_truncates_the_payload():
    big = {"document_id": 5, "blob": "A" * 100_000}
    with pytest.raises(w.InvalidMessageError) as info:
        import asyncio
        asyncio.run(w.handle_message(big))
    assert len(str(info.value)) < 400


def test_recent_processing_document_is_skipped_without_counting_an_attempt(env):
    doc = _doc("one", status="processing", meta={"ingest": {"attempts": 1}})
    doc.updated_at = datetime.now(UTC) - timedelta(seconds=5)
    store = Store(doc)
    assert env.run(store, doc) == "skipped"
    assert env.calls["embed"] == 0
    assert doc.doc_metadata["ingest"]["attempts"] == 1


def test_stale_processing_document_is_taken_over(env):
    doc = _doc("one", status="processing", meta={"ingest": {"attempts": 1}})
    doc.updated_at = datetime.now(UTC) - timedelta(days=1)
    store = Store(doc)
    assert env.run(store, doc) == "ingested"
    assert doc.doc_metadata["ingest"]["attempts"] == 2


def test_transient_error_releases_the_claim_so_the_retry_is_not_skipped(env):
    env.monkeypatch.setattr(
        w, "embed_texts", lambda _t: (_ for _ in ()).throw(ConnectionError("down"))
    )
    doc = _doc("one")
    store = Store(doc)
    with pytest.raises(TransientError):
        env.run(store, doc)
    assert doc.status == "pending"
    env.monkeypatch.setattr(w, "embed_texts", lambda ts: [[0.1] * 384 for _ in ts])
    doc.updated_at = datetime.now(UTC)  # just released: fresh timestamp, must still be claimable
    assert env.run(store, doc) == "ingested"
    assert doc.doc_metadata["ingest"]["attempts"] == 2


def test_heartbeat_keeps_a_slow_embedding_from_looking_dead(env):
    """A live worker embedding many batches refreshes updated_at after each one."""
    env.monkeypatch.setattr(w, "_EMBED_BATCH", 2)
    doc = _doc("a|b|c|d|e|f")
    store = Store(doc)
    ages = []

    def slow_embed(texts):
        if ages:  # from the 2nd batch on: how old is the timestamp the sweeper would see?
            ages.append(datetime.now(UTC) - doc.updated_at)
        else:
            ages.append(None)
        doc.updated_at = datetime.now(UTC) - timedelta(hours=1)  # this batch "took an hour"
        return [[0.1] * 384 for _ in texts]

    env.monkeypatch.setattr(w, "embed_texts", slow_embed)
    assert env.run(store, doc) == "ingested"
    assert len(ages) == 3
    assert all(a < timedelta(seconds=30) for a in ages[1:])


# --- N4: non-dict doc_metadata; N1: undecodable row; N2: timer heartbeat; N3: caps ---------

@pytest.mark.parametrize("meta", [[1, 2], "text", 7])
def test_non_dict_doc_metadata_is_treated_as_empty(env, meta):
    doc = _doc("one|two")
    doc.doc_metadata = meta
    store = Store(doc)
    assert env.run(store, doc) == "ingested"
    assert doc.doc_metadata["ingest"]["attempts"] == 1


def test_non_dict_doc_metadata_failure_path_does_not_raise(env):
    env.monkeypatch.setattr(w, "embed_texts", lambda _t: (_ for _ in ()).throw(RuntimeError("boom")))
    doc = _doc("one")
    doc.doc_metadata = [1]
    store = Store(doc)
    assert env.run(store, doc) == "failed"
    assert doc.doc_metadata["ingest"]["code"] == "error"


def test_undecodable_row_is_marked_failed_once_not_retried(env):
    marked = []

    class Bad(FakeSession):
        def get(self, *a, **k):
            raise ValueError("Exceeds the limit (4300 digits) for integer string conversion")

    env.monkeypatch.setattr(w, "mark_failed_raw", lambda _sf, i, reason: marked.append((i, reason)))
    doc_id = uuid.uuid4()
    assert w.process_document(doc_id, session_factory=lambda: Bad(Store())) == "failed"
    assert marked == [(doc_id, "stored document data could not be read")]


def test_huge_attempts_in_worker_gives_capped_reason(env):
    doc = _doc("one", meta={"ingest": {"attempts": 10**5000}})
    store = Store(doc)
    assert env.run(store, doc) == "failed"
    ingest = doc.doc_metadata["ingest"]
    assert len(ingest["error"]) < 200 and ingest["attempts"] <= 1_000_000
    assert ingest["code"] == "timeout"


def test_timer_thread_heartbeats_during_one_slow_batch(env):
    """One batch longer than the timeout still refreshes updated_at (N2)."""
    import time

    env.monkeypatch.setattr(w.settings, "processing_timeout_seconds", 3)  # beat every 1 s
    doc = _doc("a|b")
    store = Store(doc)
    beats = []
    real = w._heartbeat

    def spy(sf, did):
        beats.append(did)
        real(sf, did)

    env.monkeypatch.setattr(w, "_heartbeat", spy)

    def slow(texts):
        time.sleep(2.6)  # a single batch, no between-batch heartbeat can fire
        return [[0.1] * 384 for _ in texts]

    env.monkeypatch.setattr(w, "embed_texts", slow)
    assert env.run(store, doc) == "ingested"
    assert len(beats) >= 3  # >= 2 from the timer during the batch + 1 after it


def test_timer_thread_stops_when_embedding_raises(env):
    import threading

    env.monkeypatch.setattr(w.settings, "processing_timeout_seconds", 3)
    env.monkeypatch.setattr(w, "embed_texts", lambda _t: (_ for _ in ()).throw(RuntimeError("x")))
    doc = _doc("a")
    env.run(Store(doc), doc)
    assert not [t for t in threading.enumerate() if t.name == "ingest-heartbeat"]


def test_processing_deadline_defaults_to_three_times_the_timeout_and_is_configurable(monkeypatch):
    monkeypatch.setattr(w.settings, "processing_timeout_seconds", 100)
    monkeypatch.setattr(w.settings, "processing_max_seconds", 0)
    assert w._max_processing_seconds() == 300
    monkeypatch.setattr(w.settings, "processing_max_seconds", 50)
    assert w._max_processing_seconds() == 50


def test_timer_beats_before_the_deadline_and_stops_after_it(env):
    """Both directions of T-A1b-03: beats while within the deadline, none after it."""
    import time

    env.monkeypatch.setattr(w.settings, "processing_timeout_seconds", 3)  # beat every 1 s
    env.monkeypatch.setattr(w.settings, "processing_max_seconds", 3)
    beats = []
    env.monkeypatch.setattr(w, "_heartbeat", lambda _sf, did: beats.append(time.monotonic()))
    with w._HeartbeatTimer(lambda: None, uuid.uuid4()) as timer:
        time.sleep(4.6)
        assert timer.expired()
    assert 1 <= len(beats) <= 2  # beats at ~1 s and ~2 s; the beat at ~3 s hits the deadline
