"""CC-060/CC-061: Redis and query-cache settings."""
import pytest
from pydantic import ValidationError

from app.core.config import Settings

pytestmark = pytest.mark.unit


def _fresh(monkeypatch, **env):
    for name in (
        "REDIS_URL", "REDIS_TIMEOUT_SECONDS", "REDIS_COOLDOWN_SECONDS", "QUERY_CACHE_ENABLED",
        "QUERY_CACHE_TTL_SECONDS", "QUERY_CACHE_SEMANTIC_THRESHOLD",
        "QUERY_CACHE_MAX_ENTRIES_PER_USER", "QUERY_CACHE_BUDGET_MS",
    ):
        monkeypatch.delenv(name, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return Settings(_env_file=None)


def test_defaults_redis_off_and_exact_only_cache_policy(monkeypatch):
    s = _fresh(monkeypatch)
    assert s.redis_url == ""  # no Redis unless REDIS_URL is set
    assert s.query_cache_enabled is True
    assert s.query_cache_ttl_seconds == 3600
    # T-B1-1: semantic matching is OFF by default (1.0 = exact repeats only); it reused a wrong
    # answer for 9 of 40 question pairs at 0.95. The owner can lower it knowingly.
    assert s.query_cache_semantic_threshold == 1.0
    assert s.query_cache_max_entries_per_user == 50
    assert s.query_cache_budget_ms == 150
    assert 0 < s.redis_timeout_seconds <= 1  # short: a dead Redis must not slow requests
    assert s.redis_cooldown_seconds > 0


def test_values_come_from_the_environment(monkeypatch):
    s = _fresh(
        monkeypatch, REDIS_URL="redis://:pw@cache:6379/1", QUERY_CACHE_TTL_SECONDS="60",
        QUERY_CACHE_SEMANTIC_THRESHOLD="1.0", QUERY_CACHE_MAX_ENTRIES_PER_USER="0",
        QUERY_CACHE_ENABLED="false",
    )
    assert s.redis_url == "redis://:pw@cache:6379/1"
    assert (s.query_cache_ttl_seconds, s.query_cache_semantic_threshold) == (60, 1.0)
    assert s.query_cache_max_entries_per_user == 0 and s.query_cache_enabled is False


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("QUERY_CACHE_SEMANTIC_THRESHOLD", "1.01"),
        ("QUERY_CACHE_SEMANTIC_THRESHOLD", "-0.1"),
        ("QUERY_CACHE_TTL_SECONDS", "0"),
        ("QUERY_CACHE_BUDGET_MS", "0"),
        ("QUERY_CACHE_MAX_ENTRIES_PER_USER", "-1"),
        ("REDIS_TIMEOUT_SECONDS", "0"),
        ("REDIS_TIMEOUT_SECONDS", "60"),
        ("REDIS_COOLDOWN_SECONDS", "-1"),
    ],
)
def test_out_of_range_values_are_refused_at_startup(monkeypatch, name, value):
    with pytest.raises(ValidationError):
        _fresh(monkeypatch, **{name: value})
