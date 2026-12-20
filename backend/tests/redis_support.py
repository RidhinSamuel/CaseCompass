"""Test helpers for the Redis features: an in-memory Redis, a dead Redis, vectors with a known
cosine similarity, and a search response builder."""
import math
import uuid
from typing import Any

import fakeredis
import redis

from app.core.config import settings
from app.core.redis_client import RedisGate
from app.schemas.document import SearchHit, SearchResponse


def fake_client() -> Any:
    """An in-memory Redis with Lua support, decoding replies to str like the app's client."""
    return fakeredis.FakeRedis(decode_responses=True)


class DeadRedis:
    """Every operation raises, like a Redis that is down or timing out."""

    def __init__(self, error: type[Exception] = redis.ConnectionError) -> None:
        self.calls = 0
        self._error = error

    def __getattr__(self, name: str) -> Any:
        def boom(*_a: Any, **_k: Any) -> Any:
            self.calls += 1
            raise self._error(f"{name}: connection refused")

        return boom


def gate_with(client: Any, clock: Any = None) -> RedisGate:
    gate = RedisGate(clock=clock) if clock else RedisGate()
    gate.use_client(client)
    return gate


def unit_vec(cos_to_axis: float, dim: int | None = None) -> list[float]:
    """A unit vector whose cosine similarity to `axis()` is `cos_to_axis`."""
    dim = dim or settings.embedding_dim
    v = [0.0] * dim
    v[0] = cos_to_axis
    v[1] = math.sqrt(max(0.0, 1 - cos_to_axis**2))
    return v


def axis(dim: int | None = None) -> list[float]:
    dim = dim or settings.embedding_dim
    v = [0.0] * dim
    v[0] = 1.0
    return v


def make_hit(text: str = "The builder must pay nine percent.", doc_id: uuid.UUID | None = None):
    return SearchHit(
        chunk_id=uuid.uuid4(), document_id=doc_id or uuid.uuid4(), document_title="Judgment",
        content=text, score=0.91, case_id="CASE-1", chunk_index=0,
        vector_rank=1, bm25_rank=2, rerank_score=3.2,
    )


def make_response(query: str = "q", answer: str = "Nine percent [1].", hits: int = 1):
    return SearchResponse(
        query=query, answer=answer, hits=[make_hit() for _ in range(hits)]
    )
