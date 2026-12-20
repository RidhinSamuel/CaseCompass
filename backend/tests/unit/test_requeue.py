"""Stuck-document sweeper (CC-022) with a fake clock, fake DB and fake publisher."""
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.workers import requeue

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


class FakeDb:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


def _doc(status, age_s, attempts=None, meta=None):
    md = dict(meta or {})
    if attempts is not None:
        md["ingest"] = {"attempts": attempts}
    return SimpleNamespace(
        id=uuid.uuid4(), status=status, doc_metadata=md,
        updated_at=NOW - timedelta(seconds=age_s),
    )


@pytest.fixture()
def cfg(monkeypatch):
    monkeypatch.setattr(requeue.settings, "max_ingest_attempts", 3)
    monkeypatch.setattr(requeue.settings, "pending_requeue_after_seconds", 300)
    monkeypatch.setattr(requeue.settings, "processing_timeout_seconds", 900)


def _run(monkeypatch, docs, publish=None):
    published = []

    async def default_publish(msg):
        published.append(msg["document_id"])

    by_id = {d.id: d for d in docs}
    monkeypatch.setattr(requeue, "_stuck_ids", lambda _db, _now: list(by_id))
    monkeypatch.setattr(requeue, "_load_stuck", lambda _db, i, _now: by_id[i])
    db = FakeDb()
    counts = None

    async def go():
        nonlocal counts
        counts = await requeue.sweep_once(
            session_factory=lambda: _Ctx(db), publish=publish or default_publish, now=NOW
        )

    return db, published, go, lambda: counts


class _Ctx:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self.db

    def __exit__(self, *exc):
        return False


async def test_pending_document_is_republished_and_touched(monkeypatch, cfg):
    doc = _doc("pending", age_s=600)
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()

    assert published == [str(doc.id)]
    assert doc.status == "pending" and doc.updated_at == NOW  # not picked up again next sweep
    assert counts() == {"requeued_pending": 1, "reset_processing": 0, "failed": 0, "publish_errors": 0}


async def test_stuck_processing_is_reset_to_pending_then_published(monkeypatch, cfg):
    doc = _doc("processing", age_s=2000, attempts=1)
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()

    assert doc.status == "pending" and published == [str(doc.id)]
    assert counts()["reset_processing"] == 1


async def test_processing_document_out_of_attempts_is_failed_with_reason(monkeypatch, cfg):
    doc = _doc("processing", age_s=2000, attempts=3)
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()

    assert doc.status == "failed" and published == []
    assert "3 attempts" in doc.doc_metadata["ingest"]["error"]
    assert counts()["failed"] == 1


async def test_nothing_stuck_is_a_noop_that_reports_zero_counts(monkeypatch, cfg):
    db, published, go, counts = _run(monkeypatch, [])
    await go()
    assert published == [] and db.commits == 0
    assert counts() == {"requeued_pending": 0, "reset_processing": 0, "failed": 0, "publish_errors": 0}


async def test_broker_down_leaves_document_pending_and_counts_the_error(monkeypatch, cfg):
    async def broken(_msg):
        raise ConnectionError("broker down")

    docs = [_doc("pending", 600), _doc("pending", 700)]
    db, published, go, counts = _run(monkeypatch, docs, publish=broken)
    await go()

    assert all(d.status == "pending" for d in docs)
    assert counts()["publish_errors"] == 1  # stops at the first failure
    assert counts()["requeued_pending"] == 0


# --- hardening: garbage ingest metadata must not stop the sweep (D1) -----------------

@pytest.mark.parametrize("ingest", [{"attempts": "x"}, "str", 5, [1, 2], None, {"attempts": -1000}])
async def test_garbage_ingest_metadata_is_requeued_not_fatal(monkeypatch, cfg, ingest):
    doc = _doc("processing", age_s=2000, meta={"ingest": ingest})
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()
    assert doc.status == "pending" and published == [str(doc.id)]


async def test_huge_attempts_is_failed_by_the_sweeper(monkeypatch, cfg):
    doc = _doc("processing", age_s=2000, attempts=10**30)
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()
    assert doc.status == "failed" and published == []


async def test_one_bad_row_does_not_stop_the_batch(monkeypatch, cfg):
    class Boom(SimpleNamespace):
        @property
        def doc_metadata(self):
            raise RuntimeError("corrupt row")

    bad = Boom(id=uuid.uuid4(), status="processing", updated_at=NOW - timedelta(seconds=2000))
    good = _doc("pending", age_s=600)
    db, published, go, counts = _run(monkeypatch, [bad, good])
    await go()
    assert published == [str(good.id)]
    assert counts()["requeued_pending"] == 1


# --- N1/N3/N4: unreadable rows, capped attempts, non-dict metadata ----------------------

async def test_decode_error_fails_that_document_only(monkeypatch, cfg):
    bad, good = _doc("processing", 2000, attempts=1), _doc("pending", 600)
    raw_failed = []

    def load(_db, doc_id, _now):
        if doc_id == bad.id:
            raise ValueError("Exceeds the limit (4300 digits) for integer string conversion")
        return good

    db, published, go, counts = _run(monkeypatch, [bad, good])
    monkeypatch.setattr(requeue, "_load_stuck", load)
    monkeypatch.setattr(requeue, "mark_failed_raw", lambda _sf, i, reason: raw_failed.append((i, reason)))
    await go()

    assert raw_failed == [(bad.id, "stored document data could not be read")]
    assert published == [str(good.id)]
    assert counts()["failed"] == 1 and counts()["requeued_pending"] == 1


async def test_ids_query_does_not_load_rows(monkeypatch, cfg):
    """The select step must name only the id column, so a bad JSONB value is never decoded."""
    seen = []

    class Db:
        def scalars(self, stmt):
            seen.append(stmt)
            return []

    assert requeue._stuck_ids(Db(), NOW) == []
    sql = str(seen[0])
    assert "documents.id" in sql and "doc_metadata" not in sql.split("FROM")[0]


async def test_huge_attempts_gives_short_reason(monkeypatch, cfg):
    doc = _doc("processing", age_s=2000)
    doc.doc_metadata = {"ingest": {"attempts": 10**5000}}
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()
    err = doc.doc_metadata["ingest"]["error"]
    assert doc.status == "failed" and len(err) < 200 and doc.doc_metadata["ingest"]["attempts"] <= 1_000_000


@pytest.mark.parametrize("meta", [[1, 2], "text", 7, None])
async def test_non_dict_doc_metadata_is_requeued(monkeypatch, cfg, meta):
    doc = _doc("pending", age_s=600)
    doc.doc_metadata = meta
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()
    assert published == [str(doc.id)]


async def test_failed_exhausted_doc_keeps_other_metadata_and_code(monkeypatch, cfg):
    doc = _doc("processing", age_s=2000, attempts=3, meta={"extraction": {"page_count": 2}})
    db, published, go, counts = _run(monkeypatch, [doc])
    await go()
    assert doc.doc_metadata["extraction"] == {"page_count": 2}
    assert doc.doc_metadata["ingest"]["code"] == "timeout"
