"""Search endpoint: hybrid retrieval + LLM answer, scoped to the current user.

With Redis configured, answers are cached per user (see `app/services/cache.py`): an exact
repeat of a question (and, only if the owner lowers `QUERY_CACHE_SEMANTIC_THRESHOLD` below its
default 1.0, a very similar one) is served without retrieval or the LLM. The cache is optional and
fails open: any Redis problem is a miss and the search runs as it always did. Its time is
budgeted (`QUERY_CACHE_BUDGET_MS`) and its counters are written after the response is sent.
"""
import logging
import math
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter, hit_all
from app.core.redis_client import redis_time_budget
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
    refused = hit_all([per_minute_limiter, per_day_limiter], user_id)  # one Redis round trip
    if refused is not None:
        which, wait = refused
        period = ("this minute", "today")[which]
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
    response: Response, payload: SearchRequest, cached: cache_service.CachedAnswer, how: str,
    ctx: cache_service.CacheContext, background: BackgroundTasks,
) -> SearchResponse:
    """A cached answer for this user, shown under the question they asked."""
    ctx.events.append(how)
    background.add_task(query_cache.flush, ctx)
    response.headers["X-Cache"] = how
    return SearchResponse(
        query=payload.query, answer=cached.answer, hits=cached.hits, cache=how
    )


@router.post("", response_model=SearchResponse)
def search(
    payload: SearchRequest,
    response: Response,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchResponse:
    """Run RAG for the current user's documents only (or serve a cached answer, see above).

    The per-user search limits apply to every request, cache hit or not: a lookup still costs
    an embedding. A hit never reaches the LLM, so it does not use the LLM call cap. All Redis
    calls of the request (search limits, cache lookup, LLM cap, store) share one time budget,
    `QUERY_CACHE_BUDGET_MS`; once it is spent the rest of them are skipped (T-B1-6).
    """
    with redis_time_budget(settings.query_cache_budget_ms):
        return _search(payload, response, background, db, current_user)


def _search(
    payload: SearchRequest,
    response: Response,
    background: BackgroundTasks,
    db: Session,
    current_user: User,
) -> SearchResponse:
    _enforce_search_limits(str(current_user.id))
    # The documents version comes from the user row loaded for authentication (T-B1-2); it is
    # read before anything is retrieved, so an answer is never filed under a newer version than
    # the documents it was computed from.
    ctx = query_cache.begin(
        current_user.id, payload.case_id, payload.query, payload.top_k, current_user.docs_version,
        tags=payload.tags, source=payload.source,
    )
    query_vec: list[float] | None = None
    if ctx is not None:
        found = query_cache.fetch(ctx)  # one Redis round trip
        if found.unavailable:  # Redis did not answer: serve as if there were no cache
            ctx = None
        elif found.exact is not None:
            return _served(response, payload, found.exact, HIT, ctx, background)
        elif query_cache.semantic_enabled and not ctx.over_budget:
            query_vec = embed_query(payload.query)  # reused by the search below on a miss
            cached = query_cache.match_semantic(ctx, found, query_vec)
            if cached is not None:
                return _served(response, payload, cached, SEMANTIC_HIT, ctx, background)
    if ctx is not None:
        ctx.events.append(MISS)
    else:
        background.add_task(query_cache.record_events, current_user.id, [BYPASS])

    # The optional filters are passed only when the caller set them.
    filters: dict = {k: v for k, v in (("tags", payload.tags), ("source", payload.source)) if v}
    try:
        result = answer_question(
            db,
            user_id=current_user.id,
            query=payload.query,
            case_id=payload.case_id,
            top_k=payload.top_k,
            query_vec=query_vec,
            **filters,
        )
    except LLMUnavailableError as exc:
        if ctx is not None:
            query_cache.flush(ctx)  # the response will carry no background task
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
            headers=_retry_headers(exc.retry_after),
        ) from exc

    result.cache = MISS if ctx is not None else BYPASS
    response.headers["X-Cache"] = result.cache
    if ctx is not None:
        if (
            cacheable(result)
            and not _has_unfinished_documents(db, current_user.id, payload.case_id)
            and query_cache.store(ctx, result, query_vec)
        ):
            ctx.events.append("store")
        else:
            ctx.events.append("not-stored")
        background.add_task(query_cache.flush, ctx)
    return result
