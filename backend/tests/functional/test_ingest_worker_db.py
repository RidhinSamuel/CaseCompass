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
        db.execute(text("UPDATE documents SET status='processing' WHERE id=:i"), {"i": doc_id})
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
    from app.workers.requeue import _stuck_documents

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
        found = {d.id for d in _stuck_documents(db, datetime.now(UTC))}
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
