"""CC-060: the optional Redis connection (timeouts, circuit breaker, logging, health)."""
import logging

import pytest
import redis

from app.api.routes import health
from app.core.config import settings
from app.core.redis_client import RedisGate, RedisUnavailableError, key_prefix, redis_gate
from tests.redis_support import DeadRedis, fake_client, gate_with

pytestmark = pytest.mark.unit


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_no_url_means_disabled_and_every_call_raises(monkeypatch):
    monkeypatch.setattr(settings, "redis_url", "")
    gate = RedisGate()
    assert gate.configured is False
    assert gate.status() == "disabled"
    with pytest.raises(RedisUnavailableError):
        gate.call(lambda c: c.ping())


def test_blank_url_counts_as_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "redis_url", "   ")
    assert RedisGate().configured is False


def test_working_client_returns_the_value_and_reports_up():
    gate = gate_with(fake_client())
    assert gate.call(lambda c: c.set("k", "v") and c.get("k")) == "v"
    assert gate.status() == "up"


@pytest.mark.parametrize(
    "error", [redis.ConnectionError, redis.TimeoutError, OSError, ValueError, RuntimeError]
)
def test_any_error_becomes_redis_unavailable_never_the_original(error):
    gate = gate_with(DeadRedis(error))
    with pytest.raises(RedisUnavailableError) as info:
        gate.call(lambda c: c.get("k"))
    assert info.value.__cause__ is None  # the original (maybe secret-bearing) error is dropped


def test_circuit_breaker_skips_redis_during_the_cooldown_then_probes(monkeypatch):
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 5.0)
    clock = Clock()
    dead = DeadRedis()
    gate = gate_with(dead, clock)
    for _ in range(3):
        with pytest.raises(RedisUnavailableError):
            gate.call(lambda c: c.get("k"))
    assert dead.calls == 1  # the two later calls never reached the client
    clock.now += 5.01
    with pytest.raises(RedisUnavailableError):
        gate.call(lambda c: c.get("k"))
    assert dead.calls == 2  # one probe after the cooldown


def test_recovers_after_the_cooldown(monkeypatch, caplog):
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 5.0)
    clock = Clock()
    gate = gate_with(DeadRedis(), clock)
    with pytest.raises(RedisUnavailableError):
        gate.call(lambda c: c.get("k"))
    gate._client = fake_client()  # Redis came back
    clock.now += 6
    with caplog.at_level(logging.INFO, logger="app.core.redis_client"):
        assert gate.call(lambda c: c.ping()) is True
    assert any("reachable again" in r.message for r in caplog.records)


def test_outage_is_logged_once_a_minute_without_secrets(monkeypatch, caplog):
    monkeypatch.setattr(settings, "redis_url", "redis://:s3cretpw@cache.internal:6380/2")
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.0)  # every call probes
    clock = Clock()
    gate = gate_with(DeadRedis(), clock)
    with caplog.at_level(logging.WARNING, logger="app.core.redis_client"):
        for _ in range(5):
            with pytest.raises(RedisUnavailableError):
                gate.call(lambda c: c.get("k"))
        assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 1
        clock.now += 61
        with pytest.raises(RedisUnavailableError):
            gate.call(lambda c: c.get("k"))
        assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 2
    text = caplog.text
    assert "cache.internal:6380" in text
    assert "s3cretpw" not in text and "redis://" not in text


def test_client_is_built_with_short_timeouts_no_retries_and_the_password(monkeypatch):
    monkeypatch.setattr(settings, "redis_url", "redis://:s3cretpw@cache.internal:6380/2")
    monkeypatch.setattr(settings, "redis_timeout_seconds", 0.25)
    client = RedisGate()._build()
    kwargs = client.connection_pool.connection_kwargs
    assert kwargs["socket_connect_timeout"] == 0.25 and kwargs["socket_timeout"] == 0.25
    assert kwargs["password"] == "s3cretpw" and kwargs["db"] == 2 and kwargs["port"] == 6380
    assert client.get_retry().get_retries() == 0


def test_real_unreachable_server_fails_fast(monkeypatch):
    import socket
    import time

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()  # nothing listens here now
    monkeypatch.setattr(settings, "redis_url", f"redis://127.0.0.1:{port}/0")
    gate = RedisGate()
    t0 = time.monotonic()
    with pytest.raises(RedisUnavailableError):
        gate.call(lambda c: c.get("k"))
    assert time.monotonic() - t0 < 1.5


def test_keys_are_namespaced_by_environment(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "Production")
    assert key_prefix() == "cc:production:"


# ---- readiness --------------------------------------------------------------------------


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, *a, **k):
        return None


class _Engine:
    def connect(self):
        return _Conn()


@pytest.mark.parametrize(
    ("kind", "expected"), [(None, "disabled"), ("fake", "up"), ("dead", "down")]
)
def test_ready_reports_redis_but_stays_200(client, kind, expected, monkeypatch):
    monkeypatch.setattr(health, "engine", _Engine())
    if kind == "fake":
        redis_gate.use_client(fake_client())
    elif kind == "dead":
        redis_gate.use_client(DeadRedis())
    r = client.get("/ready")
    assert r.status_code == 200
    body = r.json()
    assert body.pop("rabbitmq") in {"up", "down"}
    assert body == {"status": "ready", "redis": expected}
