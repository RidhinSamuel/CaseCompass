"""Independent tester, batch A1b: adversarial unit tests for the worker edge-case fixes.

Open defects are `xfail(strict=True)` with their T-A1b id (docs/REQUIREMENTS.md): CI
stays green while they are open, and the test turns red once the defect is fixed, so
the marker gets removed together with the fix.
"""
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError

from app.api.deps import get_current_user
from app.db.session import get_db
from app.workers import requeue
from app.workers.ingest_meta import (
    MAX_ATTEMPTS_SEEN,
    PUBLIC_REASONS,
    parse_attempts,
    public_failure_reason,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (2.0, 0), (1e308, 0), (float("inf"), 0), ("3", 0), (True, 0), (None, 0), ([3], 0),
        ({"n": 3}, 0), (-1, 0), (10**4000, MAX_ATTEMPTS_SEEN), (MAX_ATTEMPTS_SEEN + 1, MAX_ATTEMPTS_SEEN),
        (2, 2),
    ],
)
def test_parse_attempts_odd_json_types(value, expected):
    assert parse_attempts({"attempts": value}) == expected


@pytest.mark.parametrize(
    "code", ["<img src=x onerror=alert(1)>", "__class__", "", 7, True, None, "TIMEOUT"],
)
def test_failure_reason_is_always_one_of_the_fixed_sentences(code):
    reason = public_failure_reason("failed", {"ingest": {"code": code, "error": "/srv/app.py Traceback"}})
    assert reason in PUBLIC_REASONS.values()


@pytest.mark.xfail(strict=True, reason="T-A1b-01: unhashable ingest.code raises TypeError")
@pytest.mark.parametrize("code", [[1], {"a": 1}])
def test_failure_reason_survives_unhashable_code(code):
    assert public_failure_reason("failed", {"ingest": {"code": code}}) == PUBLIC_REASONS["error"]


@pytest.fixture()
def api(app, client):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())

    class NoDb:  # validation must reject the body before any database call
        def __getattr__(self, name):
            raise AssertionError(f"database touched: {name}")

    app.dependency_overrides[get_db] = lambda: NoDb()
    yield client
    app.dependency_overrides.clear()


@pytest.mark.xfail(strict=True, reason="T-A1b-04: NaN/Infinity metadata reaches Postgres and returns 500")
@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e400"])
def test_create_document_rejects_non_finite_metadata_numbers(api, number):
    body = f'{{"title": "t", "raw_text": "some text", "metadata": {{"x": {number}}}}}'
    resp = api.post("/api/documents", content=body, headers={"Content-Type": "application/json"})
    assert resp.status_code == 422


class _DownDb:
    def __enter__(self):
        raise OperationalError("connect", {}, Exception("connection timed out"))

    def __exit__(self, *exc):
        return False


@pytest.mark.xfail(strict=True, reason="T-A1b-05: sweeper retries every id after the DB is gone")
async def test_sweep_stops_the_batch_when_the_database_is_unreachable(monkeypatch):
    ids = [uuid.uuid4() for _ in range(50)]
    opened = {"n": 0}

    class _IdsDb:
        def __enter__(self):
            return SimpleNamespace()

        def __exit__(self, *exc):
            return False

    def factory():
        opened["n"] += 1
        return _IdsDb() if opened["n"] == 1 else _DownDb()

    monkeypatch.setattr(requeue, "_stuck_ids", lambda _db, _now: ids)

    async def publish(_msg):
        raise AssertionError("nothing should be published")

    await requeue.sweep_once(session_factory=factory, publish=publish, now=datetime.now(UTC))
    # One session for the id list, then at most a couple of tries before giving up;
    # each try can block for DB_CONNECT_TIMEOUT seconds on an unresponsive host.
    assert opened["n"] <= 3
