"""Unit tests never talk to a real Redis, even if REDIS_URL is set in the environment.

Deliberately does not use the `monkeypatch` fixture: a fixture that requests it would keep it
alive until after other autouse fixtures (for example test_embeddings.py's) have torn down.
"""
import pytest

from app.core.config import settings
from app.core.redis_client import redis_gate
from app.services.cache import query_cache


@pytest.fixture(autouse=True)
def _no_real_redis():
    saved = settings.redis_url
    settings.redis_url = ""
    redis_gate.reset()
    query_cache.counts.clear()
    query_cache._user_counts.clear()
    yield
    settings.redis_url = saved
    redis_gate.reset()
    query_cache.counts.clear()
    query_cache._user_counts.clear()
