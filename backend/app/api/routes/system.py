"""System info for the Settings page: which models are configured. No secrets."""
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.schemas.case import SystemInfo

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/info", response_model=SystemInfo)
def system_info(_user: User = Depends(get_current_user)) -> SystemInfo:
    return SystemInfo(
        embedding_model=settings.hf_embedding_model,
        embedding_dim=settings.embedding_dim,
        llm_model=settings.gemini_model,
        rerank_model=settings.rerank_model,
    )
