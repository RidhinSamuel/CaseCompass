"""Search endpoint: hybrid retrieval + LLM answer, scoped to the current user.

With Redis configured, answers are cached per user (see `app/services/cache.py`): an exact
repeat of a question, or a very similar one, is served without retrieval or the LLM. The cache
is optional and fails open: any Redis problem is a miss and the search runs as it always did.
"""
import logging
import math
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import get_db
from app.models.document import Document
from app.models.user import User
from app.schemas.document import SearchRequest, SearchResponse
from app.services import cache as cache_service
from app.services.cache import BYPASS, HIT, MISS, SEMANTIC_HIT, cacheable, query_cache
from app.services.embeddings import embed_query
from app.services.rag import LLMUnavailableError, answer_question

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/search", tags=["search"])

# Per-user limits: each search embeds a query and usually calls the paid LLM. Shared through
# Redis when available. They apply to cache hits too (a hit still costs an embedding).
per_minute_limiter = SlidingWindowLimiter(
    settings.search_rate_limit_per_minute, 60, name="search-minute"
)
per_day_limiter = SlidingWindowLimiter(
    settings.search_rate_limit_per_day, 24 * 60 * 60, name="search-day"
)


def _retry_headers(seconds: float | None) -> dict[str, str] | None:
    return {"Retry-After": str(max(1, math.ceil(seconds)))} if seconds is not None else None


def _enforce_search_limits(user_id: str) -> None:
    for limiter, period in ((per_minute_limiter, "this minute"), (per_day_limiter, "today")):
        wait = limiter.hit(user_id)
        if wait is not None:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"You have reached the search limit for {period}. "
                    f"Try again in {max(1, math.ceil(wait))} seconds."
                ),
                headers=_retry_headers(wait),
            )


def _has_unfinished_documents(db: Session, user_id: uuid.UUID, case_id: str | None) -> bool:
    """True if one of the user's documents (in this case, when the search is scoped to one)
    is still pending or processing: an answer computed now may be missing its content."""
    stmt = select(
        exists().where(
            Document.user_id == user_id,
            Document.status.in_(("pending", "processing")),
            *([Document.case_id == case_id] if case_id is not None else []),
        )
    )
    try:
        return bool(db.execute(stmt).scalar())
    except Exception:  # noqa: BLE001 - when in doubt, do not cache
        log.warning("Query cache: could not check for unfinished documents; not caching")
        return True


def _served(
    response: Response, payload: SearchRequest, cached: cache_service.CachedAnswer, how: str
) -> SearchResponse:
    """A cached answer for this user, shown under the question they asked."""
    query_cache.record(how)
    response.headers["X-Cache"] = how
    return SearchResponse(
        query=payload.query, answer=cached.answer, hits=cached.hits, cache=how
    )


@router.post("", response_model=SearchResponse)
def search(
    payload: SearchRequest,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchResponse:
    """Run RAG for the current user's documents only (or serve a cached answer, see above).

    The per-user search limits apply to every request, cache hit or not: a lookup still costs
    an embedding. A hit never reaches the LLM, so it does not use the LLM call cap.
    """
    _enforce_search_limits(str(current_user.id))
    ctx = query_cache.begin(current_user.id, payload.case_id, payload.query, payload.top_k)
    query_vec: list[float] | None = None
    if ctx is not None:
        cached = query_cache.get_exact(ctx)
        if cached is not None:
            return _served(response, payload, cached, HIT)
        if query_cache.semantic_enabled:
            query_vec = embed_query(payload.query)  # reused by the search below on a miss
            cached = query_cache.get_semantic(ctx, query_vec)
            if cached is not None:
                return _served(response, payload, cached, SEMANTIC_HIT)
        query_cache.record(MISS)
    else:
        query_cache.record(BYPASS)

    try:
        result = answer_question(
            db,
            user_id=current_user.id,
            query=payload.query,
            case_id=payload.case_id,
            top_k=payload.top_k,
            query_vec=query_vec,
        )
    except LLMUnavailableError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
            headers=_retry_headers(exc.retry_after),
        ) from exc

    result.cache = MISS if ctx is not None else BYPASS
    response.headers["X-Cache"] = result.cache
    if ctx is not None:
        if cacheable(result) and not _has_unfinished_documents(
            db, current_user.id, payload.case_id
        ):
            if query_cache.store(ctx, result, query_vec):
                query_cache.record("store")
        else:
            query_cache.record("not-stored")
    return result
