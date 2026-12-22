"""Smoke: does the app boot and answer health probes?"""
import pytest
from sqlalchemy.exc import OperationalError

from app.api.routes import health
from app.core.config import settings
from app.core.redis_client import redis_gate


class _FakeConn:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, *args, **kwargs):
        return None


class _HealthyEngine:
    def connect(self):
        return _FakeConn()


class _DownEngine:
    def connect(self):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


@pytest.mark.smoke
def test_health_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.fixture()
def no_redis(monkeypatch):
    """The smoke tier must not depend on the shell: with REDIS_URL set (a shell prepared for the
    functional tests) `/ready` would report `up` or `down` (T-B1-7)."""
    monkeypatch.setattr(settings, "redis_url", "")
    redis_gate.reset()
    yield
    redis_gate.reset()


@pytest.mark.smoke
def test_ready_endpoint(client, monkeypatch, no_redis):
    monkeypatch.setattr(health, "engine", _HealthyEngine())
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready", "redis": "disabled", "rabbitmq": "down"}


@pytest.mark.smoke
def test_ready_returns_503_when_db_down(client, monkeypatch):
    monkeypatch.setattr(health, "engine", _DownEngine())
    r = client.get("/ready")
    assert r.status_code == 503
    assert r.json() == {"status": "unavailable"}


@pytest.mark.smoke
def test_openapi_available(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    schema = r.json()
    assert schema["info"]["title"] == "Case Compass"
