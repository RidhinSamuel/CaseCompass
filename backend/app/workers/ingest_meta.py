"""Defensive reading of `documents.doc_metadata["ingest"]`.

The worker and the sweeper own that key. It is JSON in a column that other code
can also write, so nothing about its shape is trusted: the API drops a
client-supplied `ingest` key, and these helpers still tolerate any value, so one
bad row can never crash a worker or the sweep.
"""
import json
from collections.abc import Callable
from typing import Any

from sqlalchemy import text

# Upper bound for a stored attempt counter. Anything larger is treated as this value
# ("exhausted"), so a corrupt huge number never ends up in a reason string or a log line.
MAX_ATTEMPTS_SEEN = 1_000_000
# Longest failure reason stored in `doc_metadata["ingest"]["error"]`.
MAX_REASON_CHARS = 500

# What the API shows for a failed document, keyed by the `code` the worker or sweeper
# stores next to the raw reason. The raw reason can contain file paths or SQL, so it is
# never returned; only these fixed sentences are.
PUBLIC_REASONS = {
    "timeout": "Processing did not finish after several attempts. Try again.",
    "corrupt": "The stored document data could not be read. Re-upload the document.",
    "error": "Processing failed. Try again or re-upload the document.",
}


def meta_dict(doc_metadata: Any) -> dict:
    """`doc_metadata` as a dict; `{}` if it is missing or any other JSON type."""
    return doc_metadata if isinstance(doc_metadata, dict) else {}


def valid_extraction(value: Any) -> dict | None:
    """The stored PDF extraction report if it has the expected shape, else None.

    The API response model rejects anything else, so a malformed value (a list, a
    missing key) must not reach it: it would turn into a 500 for the whole list.
    """
    from app.schemas.document import ExtractionReport  # local: avoids an import cycle

    if not isinstance(value, dict):
        return None
    try:
        return ExtractionReport.model_validate(value).model_dump()
    except ValueError:
        return None


def failure_state(code: str, attempts: int, reason: str) -> dict:
    """The `ingest` value stored when a document is marked failed."""
    return {
        "attempts": min(attempts, MAX_ATTEMPTS_SEEN),
        "error": reason[:MAX_REASON_CHARS],
        "code": code,
        "exhausted": True,
    }


def public_failure_reason(status: str, doc_metadata: Any) -> str | None:
    """Short fixed sentence for a failed document, else None. Never includes the raw error."""
    if status != "failed":
        return None
    code = ingest_state(doc_metadata).get("code")
    if not isinstance(code, str):  # a list/object here is unhashable; never look it up
        return PUBLIC_REASONS["error"]
    return PUBLIC_REASONS.get(code, PUBLIC_REASONS["error"])


def ingest_state(doc_metadata: Any) -> dict:
    """The `ingest` sub-dict, or `{}` if it is missing or not a dict."""
    if not isinstance(doc_metadata, dict):
        return {}
    ingest = doc_metadata.get("ingest")
    return ingest if isinstance(ingest, dict) else {}


def parse_attempts(ingest: dict) -> int:
    """Attempt count from an ingest dict; anything but a non-negative int counts as 0.

    A huge value is capped at `MAX_ATTEMPTS_SEEN`, so it still compares as "attempts
    exhausted" but stays short in reasons and logs.
    """
    value = ingest.get("attempts", 0)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return min(value, MAX_ATTEMPTS_SEEN)


def mark_failed_raw(
    session_factory: Callable[[], Any], document_id: Any, reason: str, attempts: int = 0
) -> None:
    """Mark one document failed with a plain SQL UPDATE that never decodes the old JSONB.

    Used when loading the row through the ORM raises (a value the driver cannot decode),
    so the old metadata is merged server-side (a non-object value is replaced by `{}`).
    """
    state = json.dumps(failure_state("corrupt", attempts, reason))
    with session_factory() as db:
        db.execute(
            text(
                "UPDATE documents SET status = 'failed', doc_metadata = "
                "(CASE WHEN jsonb_typeof(doc_metadata) = 'object' THEN doc_metadata ELSE '{}'::jsonb END) "
                "|| jsonb_build_object('ingest', CAST(:state AS jsonb)) WHERE id = :id"
            ),
            {"state": state, "id": document_id},
        )
        db.commit()
