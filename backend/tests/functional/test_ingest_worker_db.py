"""Functional: ingest worker, sweeper query and migration 0004 on real Postgres.

Needs a migrated database (alembic upgrade head). Test rows are created with
unique ids and deleted afterwards (users cascade to documents and chunks).
"""
import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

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
    from app.models.document import Document

    def _make(status="pending", raw_text=TEXT, meta=None):
        with session_factory() as db:
            doc = Document(
                user_id=user_id, case_id="C-1", title="t", raw_text=raw_text,
                status=status, doc_metadata=meta or {},
            )
            db.add(doc)
            db.commit()
            return doc.id

    return _make


@pytest.fixture()
def fake_models(monkeypatch):
    from app.workers import ingest_worker as w

    monkeypatch.setattr(w, "chunk_text", lambda t: [p for p in t.split("|") if p.strip()])
    monkeypatch.setattr(w, "embed_texts", lambda ts: [[0.25] * 384 for _ in ts])
    return w


def _chunk_count(session_factory, doc_id):
    from app.models.chunk import DocumentChunk

    with session_factory() as db:
        return db.scalar(
            select(func.count()).select_from(DocumentChunk).where(DocumentChunk.document_id == doc_id)
        )


def test_ingest_writes_chunks_with_owner_and_tsv(fake_models, make_doc, session_factory, user_id):
    doc_id = make_doc()
    assert fake_models.process_document(doc_id) == "ingested"

    with session_factory() as db:
        rows = db.execute(
            text(
                "SELECT d.status, d.chunk_count, c.user_id, c.case_id, c.content_len, "
                "c.content_tsv IS NOT NULL, vector_dims(c.embedding) "
                "FROM documents d JOIN document_chunks c ON c.document_id = d.id WHERE d.id = :i"
            ),
            {"i": doc_id},
        ).all()
    assert len(rows) == 5
    for status, chunk_count, uid, case_id, length, has_tsv, dims in rows:
        assert (status, chunk_count, uid, case_id, has_tsv, dims) == ("ready", 5, user_id, "C-1", True, 384)
        assert length > 0


def test_processing_twice_leaves_exactly_one_set_of_chunks(fake_models, make_doc, session_factory):
    doc_id = make_doc()
    fake_models.process_document(doc_id)
    with session_factory() as db:  # simulate: crash before 'ready' was recorded, then redelivery
        db.execute(  # the dead worker stopped touching the row long ago
            text("UPDATE documents SET status='processing', updated_at=now() - interval '1 day' WHERE id=:i"),
            {"i": doc_id},
        )
        db.commit()
    assert fake_models.process_document(doc_id) == "ingested"
    assert _chunk_count(session_factory, doc_id) == 5


def test_ready_document_is_not_reembedded(fake_models, make_doc, monkeypatch):
    doc_id = make_doc(status="ready")
    monkeypatch.setattr(fake_models, "embed_texts", lambda _t: pytest.fail("must not embed"))
    assert fake_models.process_document(doc_id) == "skipped"


def test_unique_constraint_rejects_duplicate_chunk_index(fake_models, make_doc, session_factory):
    doc_id = make_doc()
    fake_models.process_document(doc_id)
    with session_factory() as db, pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO document_chunks (id, document_id, user_id, chunk_index, content, "
                "embedding, chunk_metadata) SELECT gen_random_uuid(), document_id, user_id, "
                "chunk_index, content, embedding, chunk_metadata FROM document_chunks "
                "WHERE document_id = :i AND chunk_index = 0"
            ),
            {"i": doc_id},
        )
        db.commit()


def test_document_deleted_while_embedding_leaves_no_orphans(
    fake_models, make_doc, session_factory, monkeypatch
):
    doc_id = make_doc()

    def embed_then_delete(texts):
        with session_factory() as other:  # the user deletes the document mid-ingest
            other.execute(text("DELETE FROM documents WHERE id = :i"), {"i": doc_id})
            other.commit()
        return [[0.25] * 384 for _ in texts]

    monkeypatch.setattr(fake_models, "embed_texts", embed_then_delete)
    assert fake_models.process_document(doc_id) == "not_found"
    assert _chunk_count(session_factory, doc_id) == 0


def test_embedding_failure_leaves_failed_status_and_zero_chunks(
    fake_models, make_doc, session_factory, monkeypatch
):
    doc_id = make_doc()
    monkeypatch.setattr(fake_models, "embed_texts", lambda _t: (_ for _ in ()).throw(RuntimeError("boom")))
    assert fake_models.process_document(doc_id) == "failed"
    with session_factory() as db:
        status, meta = db.execute(
            text("SELECT status, doc_metadata FROM documents WHERE id=:i"), {"i": doc_id}
        ).one()
    assert status == "failed" and "boom" in meta["ingest"]["error"]
    assert _chunk_count(session_factory, doc_id) == 0


def test_sweeper_selects_only_old_pending_and_processing(make_doc, session_factory):
    from app.workers.requeue import _stuck_ids

    old_pending = make_doc("pending")
    old_processing = make_doc("processing")
    fresh_pending = make_doc("pending")
    old_ready = make_doc("ready")
    long_ago = datetime.now(UTC) - timedelta(days=1)
    with session_factory() as db:
        for i in (old_pending, old_processing, old_ready):
            db.execute(text("UPDATE documents SET updated_at=:t WHERE id=:i"), {"t": long_ago, "i": i})
        db.commit()
    with session_factory() as db:
        found = set(_stuck_ids(db, datetime.now(UTC)))
    assert {old_pending, old_processing} <= found
    assert fresh_pending not in found and old_ready not in found


def test_sweep_once_requeues_and_is_repeatable(make_doc, session_factory):
    import asyncio

    from app.workers.requeue import sweep_once

    doc_id = make_doc("pending")
    with session_factory() as db:
        db.execute(
            text("UPDATE documents SET updated_at=:t WHERE id=:i"),
            {"t": datetime.now(UTC) - timedelta(days=1), "i": doc_id},
        )
        db.commit()
    published = []

    async def publish(msg):
        published.append(msg["document_id"])

    first = asyncio.run(sweep_once(publish=publish))
    second = asyncio.run(sweep_once(publish=publish))
    assert str(doc_id) in published
    assert first["requeued_pending"] >= 1
    assert published.count(str(doc_id)) == 1  # touched on the first sweep, so not picked again
    assert second["requeued_pending"] == 0 or str(doc_id) not in published[1:]


def test_migration_0004_removes_existing_duplicates_and_roundtrips(make_doc, session_factory):
    """downgrade to 0003, create duplicate chunks, upgrade: duplicates gone, count fixed."""
    from alembic.config import Config

    from alembic import command

    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "..", "alembic"))
    doc_id = make_doc("ready")
    command.downgrade(cfg, "0003_bm25_columns")
    try:
        with session_factory() as db:
            for _ in range(2):  # the same chunk twice
                db.execute(
                    text(
                        "INSERT INTO document_chunks (id, document_id, user_id, chunk_index, content, "
                        "embedding, chunk_metadata) SELECT gen_random_uuid(), id, user_id, 0, 'dup', "
                        "(SELECT array_fill(0.1::real, ARRAY[384])::vector), '{}'::jsonb "
                        "FROM documents WHERE id = :i"
                    ),
                    {"i": doc_id},
                )
            db.execute(text("UPDATE documents SET chunk_count = 2 WHERE id = :i"), {"i": doc_id})
            db.commit()
    finally:
        command.upgrade(cfg, "head")
    assert _chunk_count(session_factory, doc_id) == 1
    with session_factory() as db:
        assert db.scalar(text("SELECT chunk_count FROM documents WHERE id=:i"), {"i": doc_id}) == 1


def _attempts(session_factory, doc_id):
    with session_factory() as db:
        return db.scalar(text("SELECT doc_metadata->'ingest'->>'attempts' FROM documents WHERE id=:i"), {"i": doc_id})


def test_concurrent_duplicate_delivery_does_not_burn_an_attempt(
    fake_models, make_doc, session_factory, monkeypatch
):
    """Two workers get the same message: one embeds, the other skips and counts nothing (D4)."""
    import threading

    doc_id = make_doc()
    started, release = threading.Event(), threading.Event()

    def slow_embed(texts):
        started.set()
        release.wait(timeout=10)
        return [[0.25] * 384 for _ in texts]

    monkeypatch.setattr(fake_models, "embed_texts", slow_embed)
    results = {}
    first = threading.Thread(target=lambda: results.update(a=fake_models.process_document(doc_id)))
    first.start()
    assert started.wait(timeout=10)
    second = threading.Thread(target=lambda: results.update(b=fake_models.process_document(doc_id)))
    second.start()
    second.join(timeout=10)
    release.set()
    first.join(timeout=10)

    assert results == {"a": "ingested", "b": "skipped"}
    assert _attempts(session_factory, doc_id) == "1"
    assert _chunk_count(session_factory, doc_id) == 5


def test_sweeper_does_not_reset_a_slow_live_worker(fake_models, make_doc, session_factory, monkeypatch):
    """A worker embedding for a long time heartbeats, so the sweeper leaves it alone (D3)."""
    from app.workers.requeue import _stuck_ids

    doc_id = make_doc()
    monkeypatch.setattr(fake_models, "_EMBED_BATCH", 2)
    calls, seen_stuck = [], []

    def slow_embed(texts):
        if not calls:  # first batch "took" a day
            with session_factory() as db:
                db.execute(text("UPDATE documents SET updated_at=now() - interval '1 day' WHERE id=:i"), {"i": doc_id})
                db.commit()
        else:
            with session_factory() as db:
                seen_stuck.append(doc_id in set(_stuck_ids(db, datetime.now(UTC))))
        calls.append(1)
        return [[0.25] * 384 for _ in texts]

    monkeypatch.setattr(fake_models, "embed_texts", slow_embed)
    assert fake_models.process_document(doc_id) == "ingested"
    assert seen_stuck == [False, False]


@pytest.mark.parametrize("ingest", [{"attempts": "x"}, "str", 5, [1, 2], {"attempts": -1000}])
def test_garbage_ingest_metadata_neither_breaks_worker_nor_sweeper(
    fake_models, make_doc, session_factory, ingest
):
    import asyncio

    from app.workers.requeue import sweep_once

    stuck = make_doc("processing", meta={"ingest": ingest})
    fine = make_doc("pending", meta={"ingest": ingest})
    with session_factory() as db:
        db.execute(
            text("UPDATE documents SET updated_at=now() - interval '1 day' WHERE id = ANY(:ids)"),
            {"ids": [stuck, fine]},
        )
        db.commit()
    published = []

    async def publish(msg):
        published.append(msg["document_id"])

    asyncio.run(sweep_once(publish=publish))  # must not raise
    assert {str(stuck), str(fine)} <= set(published)
    assert fake_models.process_document(stuck) == "ingested"
    assert _attempts(session_factory, stuck) == "1"


def _insert_raw_meta(session_factory, doc_id, json_text):
    """Write doc_metadata as raw JSON text (bypasses the ORM, as a direct DB write would)."""
    with session_factory() as db:
        db.execute(
            text("UPDATE documents SET doc_metadata = CAST(:m AS jsonb), "
                 "updated_at = now() - interval '1 day' WHERE id = :i"),
            {"m": json_text, "i": doc_id},
        )
        db.commit()


def test_undecodable_attempts_row_is_failed_alone_by_the_sweeper(make_doc, session_factory):
    """N1: a 5000-digit `attempts` makes JSONB decoding raise; other rows still get swept."""
    import asyncio

    from app.workers.requeue import sweep_once

    bad = make_doc("processing")
    good = make_doc("pending")
    _insert_raw_meta(session_factory, bad, '{"keep": 1, "ingest": {"attempts": %s}}' % ("9" * 5000))
    _insert_raw_meta(session_factory, good, "{}")
    published = []

    async def publish(msg):
        published.append(msg["document_id"])

    asyncio.run(sweep_once(publish=publish))

    assert str(good) in published and str(bad) not in published
    with session_factory() as db:
        status, error, code, keep = db.execute(
            text("SELECT status, doc_metadata->'ingest'->>'error', doc_metadata->'ingest'->>'code', "
                 "doc_metadata->>'keep' FROM documents WHERE id=:i"), {"i": bad}
        ).one()
    assert status == "failed" and code == "corrupt" and keep == "1"
    assert error is not None and len(error) < 200


def test_worker_fails_undecodable_row_without_retry_loop(fake_models, make_doc, session_factory):
    doc_id = make_doc("pending")
    _insert_raw_meta(session_factory, doc_id, '{"ingest": {"attempts": %s}}' % ("9" * 5000))
    assert fake_models.process_document(doc_id) == "failed"
    with session_factory() as db:
        assert db.execute(text("SELECT status FROM documents WHERE id=:i"), {"i": doc_id}).scalar() == "failed"


@pytest.mark.parametrize("raw", ["[1, 2]", '"text"', "7"])
def test_non_dict_doc_metadata_is_ingested(fake_models, make_doc, session_factory, raw):
    """N4: a top-level JSON array/string/number must not crash the worker."""
    doc_id = make_doc("pending")
    _insert_raw_meta(session_factory, doc_id, raw)
    assert fake_models.process_document(doc_id) == "ingested"
