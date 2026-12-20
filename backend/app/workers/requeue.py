"""Re-queue documents that got stuck during ingestion.

Two ways a document can be stuck:
- `pending` for too long: the API saved it but could not reach RabbitMQ
  (`documents._queue` swallows the error), or the message was lost.
- `processing` for too long: a worker died mid-job.

`sweep_once` re-publishes the first kind, resets the second kind to `pending`
and re-publishes it, and fails documents that already used `MAX_INGEST_ATTEMPTS`
(with a reason in `doc_metadata["ingest"]["error"]`). Re-publishing is safe to
repeat because the worker is idempotent. The sweep takes row locks with
`SKIP LOCKED`, so several workers can sweep at the same time without handling the
same document twice.

The ingest worker runs this every `INGEST_SWEEP_INTERVAL_SECONDS`. To run it once
(for example from cron) instead:
    uv run python -m app.workers.requeue
"""
import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, select

from app.core.config import settings
from app.core.logging import setup_logging
from app.db.session import SessionLocal
from app.models.document import Document
from app.queue.rabbitmq import rabbitmq
from app.workers.ingest_meta import ingest_state, parse_attempts

log = logging.getLogger(__name__)

_BATCH = 500


def _stuck_documents(db: Any, now: datetime) -> list[Document]:
    """Pending/processing documents whose last update is older than the thresholds."""
    pending_cutoff = now - timedelta(seconds=settings.pending_requeue_after_seconds)
    processing_cutoff = now - timedelta(seconds=settings.processing_timeout_seconds)
    stmt = (
        select(Document)
        .where(
            or_(
                and_(Document.status == "pending", Document.updated_at < pending_cutoff),
                and_(Document.status == "processing", Document.updated_at < processing_cutoff),
            )
        )
        .order_by(Document.updated_at)
        .limit(_BATCH)
        .with_for_update(skip_locked=True)
    )
    return list(db.scalars(stmt))


async def sweep_once(
    session_factory: Callable[[], Any] = SessionLocal,
    publish: Callable[[dict[str, Any]], Awaitable[None]] = rabbitmq.publish,
    now: datetime | None = None,
) -> dict[str, int]:
    """Run one sweep and return the counts (also logged when anything was stuck)."""
    now = now or datetime.now(UTC)
    counts = {"requeued_pending": 0, "reset_processing": 0, "failed": 0, "publish_errors": 0}
    to_publish: list[tuple[str, str]] = []  # (counter name, document id)

    def _handle_doc(doc: Document) -> None:
        attempts = parse_attempts(ingest_state(doc.doc_metadata))
        if doc.status == "processing" and attempts >= settings.max_ingest_attempts:
            doc.status = "failed"
            doc.doc_metadata = {
                **(doc.doc_metadata if isinstance(doc.doc_metadata, dict) else {}),
                "ingest": {
                    "attempts": attempts,
                    "error": f"worker timed out; gave up after {attempts} attempts",
                    "exhausted": True,
                },
            }
            counts["failed"] += 1
            return
        kind = "reset_processing" if doc.status == "processing" else "requeued_pending"
        doc.status = "pending"
        doc.updated_at = now  # so the next sweep does not pick it up again at once
        to_publish.append((kind, str(doc.id)))

    def select_and_update() -> None:
        with session_factory() as db:
            docs = _stuck_documents(db, now)
            for doc in docs:
                try:
                    _handle_doc(doc)
                except Exception:  # noqa: BLE001  one bad row must not stop the batch
                    log.exception("Requeue sweep skipped document %s", getattr(doc, "id", "?"))
            if docs:
                db.commit()

    await asyncio.to_thread(select_and_update)

    # Publish after the commit. If the broker is down the documents simply stay
    # `pending` and are swept again later; stop at the first error.
    for kind, doc_id in to_publish:
        try:
            await publish({"document_id": doc_id})
            counts[kind] += 1
        except Exception:  # noqa: BLE001
            counts["publish_errors"] += 1
            log.exception("Requeue sweep could not publish document %s; stopping", doc_id)
            break
    if any(counts.values()):
        log.info("Requeue sweep: %s", counts)
    else:
        log.debug("Requeue sweep: nothing stuck")
    return counts


async def _main() -> None:
    setup_logging()
    try:
        counts = await sweep_once()
        print(counts)
    finally:
        await rabbitmq.close()


if __name__ == "__main__":
    asyncio.run(_main())
