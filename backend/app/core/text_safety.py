"""Validation helpers shared by every schema and route that stores user-supplied text.

One place so the rules stay identical everywhere (documents, upload form fields, search,
register) and a new schema only has to call these.

* Postgres `TEXT`, `VARCHAR` and `JSONB` cannot hold the NUL character (`\\u0000`); the driver
  raises an error that used to surface as a `500` with the submitted text in the log
  (T-A3-3). `reject_nul` / `reject_nul_deep` turn that into a plain `422`.
* `clean_tags` normalises and limits the free-text tags of a document or search filter.
* `limit_error` builds a validation error whose message is shown to the user as is, without
  pydantic's "Value error, " prefix (T-A3-6).
"""
import unicodedata
from typing import Any

from pydantic_core import PydanticCustomError

NUL = "\x00"

# Document tags (CC-034): short free labels, at most MAX_TAGS per document after duplicates are
# removed, each at most MAX_TAG_LENGTH characters after normalisation.
MAX_TAGS = 10
MAX_TAG_LENGTH = 40
_MAX_RAW_TAG_ITEMS = 10 * MAX_TAGS  # refuse absurd lists before looping over them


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


def clean_tags(values: list[str] | None, field: str = "tags") -> list[str]:
    """Normalise a list of tags; raise a `422`-style error if it breaks a rule.

    Each tag is Unicode-normalised (NFKC), whitespace-collapsed, trimmed and case-folded
    (`"  Force  Majeure "` and `"FORCE MAJEURE"` are the same tag, `"force majeure"`). Blank
    items are dropped, duplicates are removed keeping the first position, and the result has at
    most `MAX_TAGS` tags of at most `MAX_TAG_LENGTH` characters. A NUL character, any other
    control or invisible formatting character, or a non-string item is rejected. `None` means
    no tags.
    """
    if values is None:
        return []
    if len(values) > _MAX_RAW_TAG_ITEMS:
        raise limit_error(f"{field} may have at most {MAX_TAGS} tags")
    out: list[str] = []
    seen: set[str] = set()
    for item in values:
        if not isinstance(item, str):
            raise limit_error(f"each of {field} must be text")
        reject_nul(item, field)
        tag = " ".join(unicodedata.normalize("NFKC", item).split()).casefold()
        if not tag:
            continue
        if any(unicodedata.category(ch).startswith("C") for ch in tag):
            raise limit_error(f"{field} must not contain control characters")
        if len(tag) > MAX_TAG_LENGTH:
            raise limit_error(f"each of {field} may have at most {MAX_TAG_LENGTH} characters")
        if tag not in seen:
            seen.add(tag)
            out.append(tag)
    if len(out) > MAX_TAGS:
        raise limit_error(f"{field} may have at most {MAX_TAGS} tags")
    return out
