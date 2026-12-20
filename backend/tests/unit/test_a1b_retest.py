"""Independent retest, batch A1b: tries to break the fixes for T-A1b-03/-04 and the new
RequestValidationError handler. No database or broker is used.
"""
import uuid
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.core.config import Settings
from app.db.session import get_db
from app.workers import ingest_worker as w

pytestmark = pytest.mark.unit

SECRET = "hunter2-very-secret-value"


@pytest.fixture()
def api(app, client):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())

    class NoDb:
        def __getattr__(self, name):
            raise AssertionError(f"database touched: {name}")

    app.dependency_overrides[get_db] = lambda: NoDb()
    yield client
    app.dependency_overrides.clear()


def _post(api, body: str):
    return api.post("/api/documents", content=body, headers={"Content-Type": "application/json"})


# --- 422 handler: still useful, never echoes the input --------------------------------

def test_normal_validation_error_keeps_loc_and_msg_and_hides_input(api):
    resp = _post(api, f'{{"title": "{SECRET}", "raw_text": ""}}')
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert isinstance(detail, list) and detail
    assert {"loc", "msg", "type"} <= set(detail[0])
    assert detail[0]["loc"] == ["body", "raw_text"]
    assert detail[0]["msg"]
    assert SECRET not in resp.text and "input" not in detail[0] and "ctx" not in detail[0]


def test_missing_field_and_wrong_type_report_every_error(api):
    resp = _post(api, f'{{"title": ["{SECRET}"], "metadata": "{SECRET}"}}')
    assert resp.status_code == 422
    locs = {tuple(e["loc"]) for e in resp.json()["detail"]}
    assert {("body", "title"), ("body", "raw_text"), ("body", "metadata")} <= locs
    assert SECRET not in resp.text


def test_invalid_json_is_422_without_echo(api):
    resp = _post(api, f'{{"title": "{SECRET}", ')
    assert resp.status_code == 422
    assert SECRET not in resp.text
    assert resp.json()["detail"][0]["msg"]


def test_register_validation_error_does_not_echo_the_password(client):
    resp = client.post("/api/auth/register", json={"email": "not-an-email", "password": SECRET})
    assert resp.status_code == 422
    assert SECRET not in resp.text and "not-an-email" not in resp.text


# --- T-A1b-04: non-finite numbers anywhere in metadata ------------------------------

@pytest.mark.parametrize(
    "metadata",
    ['{"a": [[{"b": NaN}]]}', '{"a": {"b": {"c": [1, 2, -Infinity]}}}', '{"x": 1e999}', '{"x": -1e400}'],
)
def test_nested_non_finite_metadata_is_422(api, metadata):
    resp = _post(api, f'{{"title": "t", "raw_text": "x", "metadata": {metadata}}}')
    assert resp.status_code == 422
    assert resp.json()["detail"][0]["loc"] == ["body", "metadata"]


def test_huge_integer_in_metadata_is_rejected_not_500(api):
    resp = _post(api, '{"title": "t", "raw_text": "x", "metadata": {"x": %s}}' % ("9" * 5000))
    assert resp.status_code in (400, 422)  # FastAPI: "There was an error parsing the body"


def test_deeply_nested_metadata_is_rejected_not_500(api):
    deep = "[" * 20000 + "]" * 20000
    resp = _post(api, f'{{"title": "t", "raw_text": "x", "metadata": {{"x": {deep}}}}}')
    assert resp.status_code in (400, 422)


# --- T-A1b-03: PROCESSING_MAX_SECONDS boundaries --------------------------------------

@pytest.mark.parametrize("value", ["-1", "-9999", "abc", "1.5"])
def test_processing_max_seconds_rejects_negative_and_non_integers(monkeypatch, value):
    monkeypatch.setenv("PROCESSING_MAX_SECONDS", value)
    with pytest.raises(ValidationError):
        Settings()


def test_processing_max_seconds_zero_means_three_times_the_timeout(monkeypatch):
    monkeypatch.setenv("PROCESSING_MAX_SECONDS", "0")
    monkeypatch.setenv("PROCESSING_TIMEOUT_SECONDS", "7")
    s = Settings()
    monkeypatch.setattr(w, "settings", s)
    assert w._max_processing_seconds() == 21


def test_huge_processing_max_seconds_does_not_crash_the_timer(monkeypatch):
    monkeypatch.setattr(w.settings, "processing_max_seconds", 10**30)
    timer = w._HeartbeatTimer(lambda: None, uuid.uuid4())
    assert timer.expired() is False


def test_deadline_shorter_than_the_beat_interval_sends_no_beat(monkeypatch):
    """PROCESSING_MAX_SECONDS=1 with a 3 s timeout (1 s beats): the first tick is already
    past the deadline, so no beat is sent and the per-batch beat is skipped too."""
    import time

    monkeypatch.setattr(w.settings, "processing_timeout_seconds", 3)
    monkeypatch.setattr(w.settings, "processing_max_seconds", 1)
    beats: list[float] = []
    monkeypatch.setattr(w, "_heartbeat", lambda _sf, _d: beats.append(time.monotonic()))
    monkeypatch.setattr(w, "embed_texts", lambda ts: (time.sleep(1.3), [[0.0] for _ in ts])[1])
    w._embed_with_heartbeat(lambda: None, uuid.uuid4(), ["a"])
    assert beats == []
