"""System info for the Settings page: which models are configured. No secrets."""
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.schemas.case import CacheStats, SystemInfo
from app.services.cache import query_cache

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/info", response_model=SystemInfo)
def system_info(_user: User = Depends(get_current_user)) -> SystemInfo:
    return SystemInfo(
        embedding_model=settings.hf_embedding_model,
        embedding_dim=settings.embedding_dim,
        llm_model=settings.gemini_model,
        rerank_model=settings.rerank_model,
    )


@router.get("/cache", response_model=CacheStats)
def cache_stats(user: User = Depends(get_current_user)) -> CacheStats:
    """The calling user's own query cache hit and miss counters (CC-061). Counters of other
    users are never shown (T-B1-9). No case or question data. Needs a login."""
    return CacheStats(**query_cache.stats(user.id))
