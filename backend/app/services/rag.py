"""RAG orchestrator — glues embeddings, hybrid search, and an LLM together.

The LLM is Google Gemini, called through its OpenAI-compatible API.
Requires `GEMINI_API_KEY`.
"""
import logging
import uuid
from functools import lru_cache

from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter
from app.schemas.document import SearchHit, SearchResponse
from app.services.embeddings import embed_query
from app.services.hybrid_search import hybrid_search

log = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are Case Compass, a judicial research assistant.
Use ONLY the retrieved documents below to answer the user's question. If the answer
cannot be found in them, say "I could not find that in your documents."

{context}"""


class LLMUnavailableError(Exception):
    """The answer could not be generated; safe to show `str(exc)` to users."""

    def __init__(
        self, message: str, *, status_code: int = 503, retry_after: float | None = None
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


# Caps outgoing LLM calls from this process so a burst of users cannot blow
# through the provider's quota (which would make every request fail).
llm_limiter = SlidingWindowLimiter(settings.llm_requests_per_minute, 60)


@lru_cache(maxsize=1)
def _get_client() -> OpenAI:
    """Create the Gemini client. Cached for the process lifetime.

    The SDK retries rate-limit (429), server (5xx), timeout and connection
    errors up to `llm_max_retries` times with exponential backoff, honouring
    the provider's Retry-After header.
    """
    log.info(
        "Using LLM %s (timeout %ss, %d retries)",
        settings.gemini_model,
        settings.llm_timeout_seconds,
        settings.llm_max_retries,
    )
    return OpenAI(
        api_key=settings.gemini_api_key,
        base_url=settings.gemini_base_url,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )


def _retry_after(exc: APIStatusError) -> float | None:
    try:
        return float(exc.response.headers.get("retry-after", ""))
    except ValueError:
        return None


def _generate(messages: list[dict[str, str]]) -> str:
    """Call the LLM, translating provider failures into LLMUnavailableError."""
    if not settings.gemini_api_key:
        log.error("GEMINI_API_KEY is not set; cannot generate answers")
        raise LLMUnavailableError("AI answers are not configured on this server.")

    wait = llm_limiter.hit("llm")
    if wait is not None:
        raise LLMUnavailableError(
            "The AI service is handling too many questions right now. Please try again shortly.",
            status_code=429,
            retry_after=wait,
        )

    try:
        response = _get_client().chat.completions.create(
            model=settings.gemini_model, messages=messages
        )
    except RateLimitError as exc:
        log.warning("LLM rate limit or quota exceeded after retries: %s", exc)
        raise LLMUnavailableError(
            "The AI service is rate-limiting requests. Please try again shortly.",
            retry_after=_retry_after(exc) or 60,
        ) from exc
    except APIConnectionError as exc:  # includes timeouts
        log.warning("LLM unreachable or timed out after retries: %s", exc)
        raise LLMUnavailableError(
            "The AI service did not respond in time. Please try again.", retry_after=15
        ) from exc
    except APIStatusError as exc:
        log.error("LLM returned HTTP %s: %s", exc.status_code, exc)
        if exc.status_code >= 500:
            raise LLMUnavailableError(
                "The AI service is temporarily unavailable. Please try again.", retry_after=30
            ) from exc
        # 400/401/403/404: bad key, unknown model or a rejected request.
        # Retrying will not help; the server configuration needs fixing.
        raise LLMUnavailableError(
            "The AI service rejected the request. Please contact the administrator.",
            status_code=502,
        ) from exc

    if not response.choices:
        raise LLMUnavailableError("The AI service returned no answer. Please try again.")
    return (response.choices[0].message.content or "").strip()


def answer_question(
    db: Session,
    *,
    user_id: uuid.UUID,
    query: str,
    case_id: str | None = None,
    top_k: int = 5,
) -> SearchResponse:
    """Run the full RAG pipeline for one user query.

    Steps:
    1. Embed the query.
    2. Retrieve from the user's own chunks (user-scoped by SQL filter):
       dense vector + BM25 candidates, fused with RRF, re-ranked by a
       cross-encoder (see services/hybrid_search.py).
    3. Build a prompt with the retrieved context.
    4. Generate an answer with Gemini.

    Raises LLMUnavailableError when the answer cannot be generated.
    """
    query_vec = embed_query(query)
    chunks = hybrid_search(
        db,
        user_id=user_id,
        query_text=query,
        query_embedding=query_vec,
        case_id=case_id,
        top_k=top_k,
    )

    if not chunks:
        return SearchResponse(
            query=query,
            answer="I could not find that in your documents.",
            hits=[],
        )

    context = "\n\n---\n\n".join(
        f"[{i + 1}] {c.content}" for i, c in enumerate(chunks)
    )
    answer_text = _generate(
        [
            {"role": "system", "content": _SYSTEM_PROMPT.format(context=context)},
            {"role": "user", "content": query},
        ]
    )

    hits = [
        SearchHit(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            document_title=c.document_title,
            content=c.content,
            score=c.score,
            case_id=c.case_id,
            chunk_index=c.chunk_index,
            vector_rank=c.vector_rank,
            bm25_rank=c.bm25_rank,
            rerank_score=c.rerank_score,
        )
        for c in chunks
    ]
    return SearchResponse(query=query, answer=answer_text, hits=hits)
