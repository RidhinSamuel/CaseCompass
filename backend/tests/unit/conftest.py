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
    # T-A9-5: the cache spends a wall-clock budget (default 150 ms); on a slow runner a unit test
    # that is not about the budget could trip it and see a miss. Tests about the budget set
    # their own value with monkeypatch (which runs after this fixture).
    saved_budget = settings.query_cache_budget_ms
    settings.query_cache_budget_ms = 5000
    redis_gate.reset()
    query_cache.counts.clear()
    query_cache._user_counts.clear()
    yield
    settings.redis_url = saved
    settings.query_cache_budget_ms = saved_budget
    redis_gate.reset()
    query_cache.counts.clear()
    query_cache._user_counts.clear()
