"""Pydantic schemas for documents and search results."""
import math
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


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


def clean_case_id(value: str | None) -> str | None:
    """Blank (empty or whitespace-only) case id means "no case" (None) on every create
    path; a NUL byte is rejected because Postgres cannot store it in text (T-B2-1, T-B2-3).
    Any other id is kept exactly as given."""
    if value is None:
        return None
    if "\x00" in value:
        raise ValueError("case_id must not contain a NUL byte")
    return value if value.strip() else None


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    case_id: str | None = Field(default=None, max_length=128)
    raw_text: str = Field(min_length=1)
    metadata: dict = Field(default_factory=dict)

    @field_validator("case_id")
    @classmethod
    def _clean_case_id(cls, value: str | None) -> str | None:
        return clean_case_id(value)

    @field_validator("metadata")
    @classmethod
    def _finite_numbers_only(cls, value: dict) -> dict:
        """Reject NaN / Infinity / 1e400: Postgres JSONB cannot store them (T-A1b-04)."""
        if not _all_finite(value):
            raise ValueError("metadata must not contain NaN or Infinity")
        return value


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
    extraction: ExtractionReport | None = None
    # Short fixed sentence, set only when status is "failed". Never the raw error.
    failure_reason: str | None = None

    model_config = ConfigDict(from_attributes=True)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1024)
    case_id: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("case_id")
    @classmethod
    def _clean_case_id(cls, value: str | None) -> str | None:
        return clean_case_id(value)


class SearchHit(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    content: str
    # Relevance in [0, 1]: sigmoid of the cross-encoder logit when re-ranking
    # ran, otherwise the normalised RRF score.
    score: float
    case_id: str | None
    chunk_index: int
    # Where the chunk ranked in each retrieval branch (1-based; None = not found
    # there) and the raw cross-encoder logit (None if re-ranking did not run).
    vector_rank: int | None = None
    bm25_rank: int | None = None
    rerank_score: float | None = None


class SearchResponse(BaseModel):
    query: str
    answer: str
    hits: list[SearchHit]
