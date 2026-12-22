"""Pydantic schemas for documents and search results."""
import json
import math
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.chunk_meta import SourceName
from app.core.config import settings
from app.core.text_safety import clean_tags, limit_error, reject_nul, reject_nul_deep

# Metadata keys the server writes itself; a client-supplied value is dropped.
RESERVED_METADATA_KEYS = frozenset({"ingest", "extraction", "page_count"})


def _all_finite(value: Any) -> bool:
    """False if any float anywhere in a JSON value is NaN or infinite (iterative)."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, float) and not math.isfinite(item):
            return False
        if isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return True


def _depth(value: Any) -> int:
    """Nesting depth of a JSON value (iterative, so a deep payload cannot recurse)."""
    deepest = 0
    stack = [(value, 1)]
    while stack:
        item, level = stack.pop()
        if isinstance(item, dict):
            children = list(item.values())
        elif isinstance(item, list):
            children = item
        else:
            continue
        deepest = max(deepest, level)
        stack.extend((c, level + 1) for c in children)
    return deepest


def clean_case_id(value: str | None) -> str | None:
    """Blank (empty or whitespace-only) case id means "no case" (None) on every create
    path; a NUL byte is rejected because Postgres cannot store it in text (T-B2-1, T-B2-3).
    Any other id is kept exactly as given."""
    if value is None:
        return None
    reject_nul(value, "case_id")
    return value if value.strip() else None


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    case_id: str | None = Field(default=None, max_length=128)
    raw_text: str = Field(min_length=1)
    metadata: dict = Field(default_factory=dict)
    # Free labels (CC-034): trimmed, case-folded and de-duplicated, at most MAX_TAGS of
    # MAX_TAG_LENGTH characters (core/text_safety.py). `source` and `permissions` are set by the
    # server (`paste` and `private`), not accepted from the client.
    tags: list[str] = Field(default_factory=list)

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str]) -> list[str]:
        return clean_tags(value, "tags")

    @field_validator("title")
    @classmethod
    def _title_no_nul(cls, value: str) -> str:
        return reject_nul(value, "title")

    @field_validator("case_id")
    @classmethod
    def _clean_case_id(cls, value: str | None) -> str | None:
        return clean_case_id(value)

    @field_validator("raw_text")
    @classmethod
    def _raw_text_cap(cls, value: str) -> str:
        if len(value) > settings.max_raw_text_chars:
            raise limit_error(f"raw_text is longer than {settings.max_raw_text_chars} characters")
        return reject_nul(value, "raw_text")

    @field_validator("metadata")
    @classmethod
    def _finite_numbers_only(cls, value: dict) -> dict:
        """Reject NaN / Infinity / 1e400: Postgres JSONB cannot store them (T-A1b-04)."""
        if not _all_finite(value):
            raise limit_error("metadata must not contain NaN or Infinity")
        if _depth(value) > settings.max_metadata_depth:
            raise limit_error(f"metadata is nested deeper than {settings.max_metadata_depth} levels")
        reject_nul_deep(value, "metadata")
        if len(json.dumps(value, separators=(",", ":"))) > settings.max_metadata_bytes:
            raise limit_error(f"metadata is larger than {settings.max_metadata_bytes} bytes")
        return {k: v for k, v in value.items() if k not in RESERVED_METADATA_KEYS}


class ExtractionReport(BaseModel):
    """Which pages of an uploaded PDF were read. Page numbers are 1-based."""

    page_count: int
    text_page_count: int
    scanned_pages: list[int] = Field(default_factory=list)
    blank_pages: list[int] = Field(default_factory=list)
    pages_with_unread_images: list[int] = Field(default_factory=list)


class DocumentRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    case_id: str | None
    title: str
    source_filename: str | None = None
    status: str
    chunk_count: int
    created_at: datetime
    # `upload` (PDF) or `paste` (text), and the document's tags; copied onto its chunks.
    source: SourceName = "paste"
    tags: list[str] = Field(default_factory=list)
    extraction: ExtractionReport | None = None
    # Short fixed sentence, set only when status is "failed". Never the raw error.
    failure_reason: str | None = None

    model_config = ConfigDict(from_attributes=True)

    @field_validator("tags", mode="before")
    @classmethod
    def _tags_none_is_empty(cls, value: Any) -> Any:
        """A row not yet flushed has no column defaults applied; None means no tags."""
        return [] if value is None else value

    @field_validator("source", mode="before")
    @classmethod
    def _source_none_is_paste(cls, value: Any) -> Any:
        return "paste" if value is None else value


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1024)
    case_id: str | None = Field(default=None, max_length=128)
    top_k: int = Field(default=5, ge=1, le=20)
    # Optional filters (CC-034), applied inside both retrieval branches: only chunks that carry
    # ANY of `tags` (normalised like document tags), and/or that came from `source`.
    tags: list[str] | None = None
    source: SourceName | None = None

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str] | None) -> list[str] | None:
        return clean_tags(value, "tags") or None  # an empty filter is no filter

    @field_validator("query")
    @classmethod
    def _query_no_nul(cls, value: str) -> str:
        return reject_nul(value, "query")

    @field_validator("case_id")
    @classmethod
    def _clean_case_id(cls, value: str | None) -> str | None:
        return clean_case_id(value)


class SearchHit(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    content: str
    # Ordering score in [0, 1]: sigmoid of the cross-encoder logit when re-ranking
    # ran, otherwise the normalised RRF score.
    score: float
    case_id: str | None
    chunk_index: int
    # Where the chunk ranked in each retrieval branch (1-based; None = not found
    # there) and the raw cross-encoder logit (None if re-ranking did not run).
    vector_rank: int | None = None
    bm25_rank: int | None = None
    rerank_score: float | None = None
    # CC-034: how the chunk's document arrived (`upload` or `paste`) and its tags. `source` is
    # None only for answers cached before these fields existed.
    source: SourceName | None = None
    tags: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    answer: str
    hits: list[SearchHit]
    # Query cache outcome (also sent as the `X-Cache` header): "hit" = this exact question
    # (after normalising case and spaces) was answered before for the same documents,
    # "semantic-hit" = a very similar question was, "miss" = answered now, "bypass" = the cache
    # was not used (Redis not configured or unreachable).
    cache: Literal["hit", "semantic-hit", "miss", "bypass"] | None = None
