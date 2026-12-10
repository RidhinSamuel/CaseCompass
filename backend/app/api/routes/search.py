"""Search endpoint: hybrid retrieval + LLM answer, scoped to the current user."""
import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.document import SearchRequest, SearchResponse
from app.services.rag import LLMUnavailableError, answer_question

router = APIRouter(prefix="/api/search", tags=["search"])

# Per-user limits: each search embeds a query and usually calls the paid LLM.
per_minute_limiter = SlidingWindowLimiter(settings.search_rate_limit_per_minute, 60)
per_day_limiter = SlidingWindowLimiter(settings.search_rate_limit_per_day, 24 * 60 * 60)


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


@router.post("", response_model=SearchResponse)
def search(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchResponse:
    """Run RAG for the current user's documents only."""
    _enforce_search_limits(str(current_user.id))
    try:
        return answer_question(
            db,
            user_id=current_user.id,
            query=payload.query,
            case_id=payload.case_id,
            top_k=payload.top_k,
        )
    except LLMUnavailableError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
            headers=_retry_headers(exc.retry_after),
        ) from exc
