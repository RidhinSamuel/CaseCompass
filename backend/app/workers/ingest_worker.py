"""Ingestion worker.

Runs as its own process (or as many replicas as you want). Consumes
ingestion events from RabbitMQ, chunks + embeds the document, and writes
chunks to Postgres with the owner's user_id/case_id so retrieval is
user-scoped by construction. Every chunk also gets the document's `permissions`, `tags` and
`source` (CC-034); a re-run replaces the chunks and writes the same values again.

Reliability rules (all enforced here, see docs/architecture.md "Ingestion reliability"):
- Idempotent: only `pending`/`processing` documents are worked on; the chunk
  write deletes the document's old chunks and inserts the new set in one
  transaction under a row lock, and `(document_id, chunk_index)` is unique.
  A redelivered message therefore never doubles the chunks.
- Bounded retries: every attempt is counted in `documents.doc_metadata["ingest"]`.
  Transient errors (DB connection, model host down) raise `TransientError` so the
  consumer retries with backoff; after `MAX_INGEST_ATTEMPTS` the document is
  `failed` with a stored reason. Other errors fail the document at once.
- Graceful shutdown: SIGTERM/SIGINT let the in-flight job finish, then exit.
- Logs and metrics: every log line of a job carries `job=<document id>` (the id is the job id);
  job count/duration/failures are served on `WORKER_METRICS_PORT` (`app.workers.metrics_server`).
- A sweeper (`app.workers.requeue`) re-publishes stuck documents; it runs
  inside this process every `INGEST_SWEEP_INTERVAL_SECONDS` unless set to 0.

Start locally:
    uv run python -m app.workers.ingest_worker
"""
import asyncio
import contextvars
import logging
import signal
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete
from sqlalchemy.exc import InterfaceError, OperationalError

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.observability import job_id_var, metrics
from app.db.session import SessionLocal
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.queue.rabbitmq import TransientError, rabbitmq
from app.schemas.document import is_blank_case_id
from app.services.chunker import chunk_text
from app.services.docs_version import bump_docs_version
from app.services.embeddings import embed_texts
from app.workers.heartbeat import heartbeat_forever
from app.workers.ingest_meta import (
    failure_state,
    ingest_state,
    mark_failed_raw,
    meta_dict,
    parse_attempts,
)

log = logging.getLogger(__name__)

_TRANSIENT = (OperationalError, InterfaceError, ConnectionError, TimeoutError)
_DB_DOWN = (OperationalError, InterfaceError)
_EMBED_BATCH = 32  # chunks per embedding call; `updated_at` is refreshed after each batch
_MAX_PAYLOAD_REPR = 200


class InvalidMessageError(ValueError):
    """The queue message has no usable document_id; it is dead-lettered."""


@dataclass
class _Claim:
    raw_text: str
    user_id: uuid.UUID
    case_id: str | None
    source_filename: str | None
    attempts: int


def _reason(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"[:500]


def _fail(doc: Document, attempts: int, reason: str, code: str = "error") -> None:
    """Mark a document failed; `exhausted` lets a later user retry start a fresh count.

    `code` ("error" or "timeout") picks the fixed sentence the API shows; `reason` is the
    raw, length-capped text kept for operators only.
    """
    doc.status = "failed"
    doc.doc_metadata = {
        **meta_dict(doc.doc_metadata),
        "ingest": failure_state(code, attempts, reason),
    }


def _recently_touched(doc: Document) -> bool:
    """True if a worker updated the document within PROCESSING_TIMEOUT_SECONDS."""
    updated = getattr(doc, "updated_at", None)
    if updated is None:
        return False
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=UTC)
    return datetime.now(UTC) - updated < timedelta(seconds=settings.processing_timeout_seconds)


def _heartbeat(session_factory: Callable[[], Any], document_id: uuid.UUID) -> None:
    """Refresh `updated_at` so the sweeper can tell this live worker from a dead one.

    Best effort: a failure here must not fail the ingestion.
    """
    try:
        with session_factory() as db:
            doc = db.get(Document, document_id)
            if doc is not None and doc.status == "processing":
                doc.updated_at = datetime.now(UTC)
                db.commit()
    except Exception:  # noqa: BLE001
        log.warning("Could not refresh heartbeat for document %s", document_id, exc_info=True)


def _release(session_factory: Callable[[], Any], document_id: uuid.UUID) -> None:
    """Hand a document back (`pending`) before a retry, so the retry is not skipped as
    "being processed". The attempt count is kept. Best effort: if the database is down
    the sweeper resets the document after PROCESSING_TIMEOUT_SECONDS."""
    try:
        with session_factory() as db:
            doc = db.get(Document, document_id, with_for_update=True)
            if doc is not None and doc.status == "processing":
                doc.status = "pending"
                db.commit()
    except Exception:  # noqa: BLE001
        log.warning("Could not release document %s before retry", document_id, exc_info=True)


def _max_processing_seconds() -> float:
    """Longest a live worker keeps one document looking alive (T-A1b-03)."""
    return float(settings.processing_max_seconds or 3 * settings.processing_timeout_seconds)


class _HeartbeatTimer:
    """Refresh `updated_at` from a background thread while the embedder is busy (N2).

    One embedding batch can take longer than `PROCESSING_TIMEOUT_SECONDS`; refreshing
    only between batches would let the sweeper reset a live worker. The thread beats
    every `PROCESSING_TIMEOUT_SECONDS / 3` seconds (at least 1) and stops cleanly when
    the block exits (the stop event wakes it at once; `join` waits for a beat in flight).
    It uses its own session, so it shares nothing with the worker's session.
    Hard deadline: once the document has been processing for `_max_processing_seconds()`
    (`PROCESSING_MAX_SECONDS`, default 3 x `PROCESSING_TIMEOUT_SECONDS`) the thread stops
    beating, so a hung embedding call goes stale and the sweeper recovers the document.
    Limit: a thread cannot beat while the whole process is frozen or killed; that
    case is what the sweeper is for.
    """

    def __init__(self, session_factory: Callable[[], Any], document_id: uuid.UUID) -> None:
        self._session_factory = session_factory
        self._document_id = document_id
        self._stop = threading.Event()
        self.started = time.monotonic()
        # A thread does not inherit context variables: run it in a copy so its log lines carry the job id.
        ctx = contextvars.copy_context()
        self._thread = threading.Thread(
            target=ctx.run, args=(self._run,), name="ingest-heartbeat", daemon=True
        )

    def _run(self) -> None:
        interval = max(1.0, settings.processing_timeout_seconds / 3)
        while not self._stop.wait(interval):
            if self.expired():
                log.error("Document %s exceeded the processing deadline; no more heartbeats",
                          self._document_id)
                return
            _heartbeat(self._session_factory, self._document_id)

    def expired(self) -> bool:
        return time.monotonic() - self.started >= _max_processing_seconds()

    def __enter__(self) -> "_HeartbeatTimer":
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=30)


def _embed_with_heartbeat(
    session_factory: Callable[[], Any], document_id: uuid.UUID, chunks: list[str]
) -> list[list[float]]:
    """Embed in batches; refresh the heartbeat after each batch and from a timer thread."""
    vectors: list[list[float]] = []
    with _HeartbeatTimer(session_factory, document_id) as timer:
        for start in range(0, len(chunks), _EMBED_BATCH):
            vectors.extend(embed_texts(chunks[start : start + _EMBED_BATCH]))
            if not timer.expired():
                _heartbeat(session_factory, document_id)
    return vectors


def _claim(db: Any, document_id: uuid.UUID) -> str | _Claim:
    """Lock the document, check it still needs work and count this attempt.

    Returns an outcome string ("not_found", "skipped", "failed") or a `_Claim`.
    """
    doc = db.get(Document, document_id, with_for_update=True)
    if doc is None:
        log.warning("Document %s not found (deleted?), skipping", document_id)
        return "not_found"
    if doc.status not in ("pending", "processing"):
        log.info("Document %s is %s, nothing to do", document_id, doc.status)
        return "skipped"

    if doc.status == "processing" and _recently_touched(doc):
        # Another worker holds this document (duplicate delivery): do not count an attempt.
        log.info("Document %s is being processed by another worker, skipping", document_id)
        return "skipped"

    ingest = dict(ingest_state(doc.doc_metadata))
    if ingest.get("exhausted"):  # failed earlier, then retried by the user or the sweeper
        ingest = {}
    attempts = parse_attempts(ingest)
    if attempts >= settings.max_ingest_attempts:
        _fail(
            doc, attempts,
            f"gave up after {attempts} attempts (worker crashed or timed out)", "timeout",
        )
        db.commit()
        log.error("Document %s failed: exceeded %d attempts", document_id, attempts)
        return "failed"

    doc.status = "processing"
    doc.doc_metadata = {**meta_dict(doc.doc_metadata), "ingest": {"attempts": attempts + 1}}
    db.commit()
    return _Claim(doc.raw_text, doc.user_id, doc.case_id, doc.source_filename, attempts + 1)


def _write_chunks(db: Any, document_id: uuid.UUID, claim: _Claim, chunks: list[str],
                  vectors: list[list[float]]) -> str:
    """Replace the document's chunks and mark it ready, in one transaction.

    Holds the document row lock, so a concurrent delete waits and cascades, and a
    second worker that embedded the same document sees `ready` and skips.
    """
    doc = db.get(Document, document_id, with_for_update=True)
    if doc is None:
        db.rollback()
        log.warning("Document %s was deleted during processing; discarding chunks", document_id)
        return "not_found"
    if doc.status != "processing":
        db.rollback()
        log.info("Document %s became %s while processing; discarding", document_id, doc.status)
        return "skipped"

    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
    db.add_all(
        [
            DocumentChunk(
                document_id=doc.id,
                user_id=doc.user_id,   # propagate ownership onto every chunk
                case_id=doc.case_id,
                chunk_index=i,
                content=text,
                embedding=vec,
                chunk_metadata={
                    "case_id": doc.case_id,
                    "source_filename": doc.source_filename,
                },
                # CC-034: the document's access label, tags and origin go on every chunk
                # (a fresh list per chunk, so no two rows share one mutable object).
                permissions=doc.permissions,
                tags=list(doc.tags or []),
                source=doc.source,
            )
            for i, (text, vec) in enumerate(zip(chunks, vectors, strict=True))
        ]
    )
    doc.chunk_count = len(chunks)
    doc.status = "ready"
    bump_docs_version(db, doc.user_id)  # same transaction: the new text is searchable only now
    db.commit()
    log.info("Ingested document %s: %d chunks (attempt %d)", document_id, len(chunks), claim.attempts)
    return "ingested"


def _record_failure(
    session_factory: Callable[[], Any], document_id: uuid.UUID, attempts: int, reason: str,
    code: str = "error",
) -> None:
    with session_factory() as db:
        doc = db.get(Document, document_id, with_for_update=True)
        if doc is not None and doc.status == "processing":
            _fail(doc, attempts, reason, code)
            db.commit()


def process_document(
    document_id: uuid.UUID, session_factory: Callable[[], Any] = SessionLocal
) -> str:
    """Chunk + embed one document. Returns "ingested", "skipped", "not_found" or "failed".

    Raises `TransientError` when the failure is worth retrying and attempts remain.
    The document id is the job id: it is put in `job_id_var` so every log line of this job
    carries it, and the job's outcome and duration go to the worker metrics (CC-104).
    """
    token = job_id_var.set(str(document_id))
    start = time.perf_counter()
    outcome = "failed"
    try:
        try:
            outcome = _process_document(document_id, session_factory)
        except TransientError:
            outcome = "retry"
            raise
        return outcome
    finally:
        metrics.observe_ingest_job(outcome, time.perf_counter() - start)
        job_id_var.reset(token)


def _process_document(
    document_id: uuid.UUID, session_factory: Callable[[], Any]
) -> str:
    try:
        with session_factory() as db:
            claim = _claim(db, document_id)
    except _DB_DOWN as exc:
        raise TransientError(_reason(exc)) from exc
    except (ValueError, TypeError, RecursionError) as exc:
        # The row cannot be decoded (for example a corrupt JSONB value): retrying cannot
        # help, so fail this one document without reading it again (N1).
        log.error("Document %s cannot be read (%s); marking it failed", document_id, type(exc).__name__)
        try:
            mark_failed_raw(session_factory, document_id, "stored document data could not be read")
        except _DB_DOWN as db_exc:
            raise TransientError(_reason(db_exc)) from db_exc
        return "failed"
    if isinstance(claim, str):
        return claim

    try:
        chunks = chunk_text(claim.raw_text)
        if not chunks or is_blank_case_id(claim.raw_text):
            # Nothing searchable (blank or invisible-only text stored before the API rejected it, T-R3-3): fail with a
            # reason rather than ending `ready` with 0 chunks (T-U1-6).
            raise ValueError("document has no text to index")
        vectors = _embed_with_heartbeat(session_factory, document_id, chunks)  # slow, no lock held
        with session_factory() as db:
            try:
                outcome = _write_chunks(db, document_id, claim, chunks, vectors)
            except Exception:
                db.rollback()
                raise
        return outcome
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, _TRANSIENT) and claim.attempts < settings.max_ingest_attempts:
            log.warning(
                "Transient error ingesting %s (attempt %d/%d): %s",
                document_id, claim.attempts, settings.max_ingest_attempts, exc,
            )
            _release(session_factory, document_id)
            raise TransientError(_reason(exc)) from exc
        if isinstance(exc, _TRANSIENT):
            reason, code = f"transient error after {claim.attempts} attempts: {_reason(exc)}", "timeout"
        else:
            reason, code = _reason(exc), "error"
        log.exception("Ingestion failed for document %s", document_id)
        try:
            _record_failure(session_factory, document_id, claim.attempts, reason, code)
        except _DB_DOWN as db_exc:
            raise TransientError(_reason(db_exc)) from db_exc
        return "failed"


async def handle_message(payload: dict[str, Any]) -> None:
    """RabbitMQ message handler dispatched by the queue consumer."""
    raw = payload.get("document_id")
    try:
        doc_id = uuid.UUID(raw)
    except (AttributeError, TypeError, ValueError) as exc:
        shown = repr(payload)
        if len(shown) > _MAX_PAYLOAD_REPR:
            shown = shown[:_MAX_PAYLOAD_REPR] + "...(truncated)"
        raise InvalidMessageError(f"missing or invalid document_id in message: {shown}") from exc
    # Run the sync DB/embedding work in a thread so we don't block the loop.
    await asyncio.to_thread(process_document, doc_id)


async def _sweep_forever(stop: asyncio.Event) -> None:
    from app.workers.requeue import sweep_once

    interval = settings.ingest_sweep_interval_seconds
    while not stop.is_set():
        try:
            await sweep_once()
        except Exception:  # noqa: BLE001
            log.exception("Requeue sweep failed; will try again")
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval)


async def main() -> None:
    setup_logging(settings.log_level, settings.log_format)
    log.info("Starting Case Compass ingest worker")
    metrics_server = None
    if settings.worker_metrics_port > 0:
        from app.workers.metrics_server import start_metrics_server

        try:
            metrics_server = start_metrics_server(
                settings.worker_metrics_host, settings.worker_metrics_port
            )
        except (OSError, OverflowError) as exc:  # busy or invalid port/host: ingest matters more
            log.warning("Worker metrics listener not started (%s); running without metrics", exc)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        with suppress(NotImplementedError):  # not available on Windows event loops
            loop.add_signal_handler(sig, stop.set)

    beat = asyncio.create_task(heartbeat_forever(stop))
    sweeper = None
    if settings.ingest_sweep_interval_seconds > 0:
        sweeper = asyncio.create_task(_sweep_forever(stop))
    try:
        await rabbitmq.consume(handle_message, prefetch=4, stop_event=stop)
    finally:
        stop.set()
        await beat
        if sweeper:
            await sweeper
        await rabbitmq.close()
        if metrics_server is not None:
            metrics_server.shutdown()
            metrics_server.server_close()
    log.info("Ingest worker stopped")


if __name__ == "__main__":
    asyncio.run(main())
