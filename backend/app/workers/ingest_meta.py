"""Defensive reading of `documents.doc_metadata["ingest"]`.

The worker and the sweeper own that key. It is JSON in a column that other code
can also write, so nothing about its shape is trusted: the API drops a
client-supplied `ingest` key, and these helpers still tolerate any value, so one
bad row can never crash a worker or the sweep.
"""
from typing import Any


def ingest_state(doc_metadata: Any) -> dict:
    """The `ingest` sub-dict, or `{}` if it is missing or not a dict."""
    if not isinstance(doc_metadata, dict):
        return {}
    ingest = doc_metadata.get("ingest")
    return ingest if isinstance(ingest, dict) else {}


def parse_attempts(ingest: dict) -> int:
    """Attempt count from an ingest dict; anything but a non-negative int counts as 0.

    A huge value is returned as is, so it compares as "attempts exhausted".
    """
    value = ingest.get("attempts", 0)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value
