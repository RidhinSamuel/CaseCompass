"""Validation helpers shared by every schema and route that stores user-supplied text.

One place so the rules stay identical everywhere (documents, upload form fields, search,
register) and a new schema only has to call these.

* Postgres `TEXT`, `VARCHAR` and `JSONB` cannot hold the NUL character (`\\u0000`); the driver
  raises an error that used to surface as a `500` with the submitted text in the log
  (T-A3-3). `reject_nul` / `reject_nul_deep` turn that into a plain `422`.
* `limit_error` builds a validation error whose message is shown to the user as is, without
  pydantic's "Value error, " prefix (T-A3-6).
"""
from typing import Any

from pydantic_core import PydanticCustomError

NUL = "\x00"


def limit_error(message: str) -> PydanticCustomError:
    """A validation error whose `msg` is exactly `message` (no "Value error, " prefix)."""
    return PydanticCustomError("limit_exceeded", "{message}", {"message": message})


def has_nul(value: str) -> bool:
    return NUL in value


def reject_nul(value: str | None, field: str) -> str | None:
    """Return `value` unchanged, or raise a `422`-style error if it contains a NUL character."""
    if value is not None and NUL in value:
        raise limit_error(f"{field} must not contain the NUL character (\\u0000)")
    return value


def reject_nul_deep(value: Any, field: str) -> Any:
    """Like `reject_nul` for a JSON value: every string, dict key and list item (iterative)."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            reject_nul(item, field)
        elif isinstance(item, dict):
            for key, child in item.items():
                reject_nul(key if isinstance(key, str) else None, field)
                stack.append(child)
        elif isinstance(item, list):
            stack.extend(item)
    return value
