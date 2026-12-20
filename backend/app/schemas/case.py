"""Schemas for the derived "case" view: a case is the set of one user's documents that
share a `case_id`. There is no `cases` table."""
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.document import DocumentRead


class CaseSummary(BaseModel):
    case_id: str
    document_count: int
    chunk_count: int
    # Documents per status (`pending`, `processing`, `ready`, `failed`). Only statuses
    # that occur are listed.
    status_counts: dict[str, int] = Field(default_factory=dict)
    # Newest `created_at` of the case's documents.
    last_activity: datetime


class CaseDetail(CaseSummary):
    documents: list[DocumentRead]


class SystemInfo(BaseModel):
    """Non-secret configuration shown on the Settings page."""

    embedding_model: str
    embedding_dim: int
    llm_model: str
    rerank_model: str


class CacheStats(BaseModel):
    """The calling user's own query cache counters, see `GET /api/system/cache`."""

    enabled: bool
    redis: str  # "up", "down" or "disabled"
    scope: str  # "all processes" (counters from Redis) or "this process" (Redis unavailable)
    hits: int
    semantic_hits: int
    misses: int
    bypassed: int
    stored: int
    not_stored: int
    bad_values: int
    hit_ratio: float | None
    semantic_threshold: float
    ttl_seconds: int
    this_process: dict[str, int]
