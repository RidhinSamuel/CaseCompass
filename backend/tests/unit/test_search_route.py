"""Route tests for /api/search limits and LLM error handling (RAG mocked)."""
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import search as search_route
from app.db.session import get_db
from app.schemas.document import SearchResponse
from app.services.rag import LLMUnavailableError

pytestmark = pytest.mark.unit

BODY = {"query": "Was force majeure accepted?"}


@pytest.fixture()
def setup(app, client, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="user-1", docs_version=0)
    app.dependency_overrides[get_db] = lambda: None
    search_route.per_minute_limiter.reset()
    search_route.per_day_limiter.reset()
    yield client, monkeypatch
    app.dependency_overrides.clear()
    search_route.per_minute_limiter.reset()
    search_route.per_day_limiter.reset()


def _ok(*_args, **_kwargs):
    return SearchResponse(query=BODY["query"], answer="Yes.", hits=[])


def test_search_returns_answer(setup):
    client, monkeypatch = setup
    monkeypatch.setattr(search_route, "answer_question", _ok)
    r = client.post("/api/search", json=BODY)
    assert r.status_code == 200
    assert r.json()["answer"] == "Yes."


def test_per_user_minute_limit_returns_429(setup):
    client, monkeypatch = setup
    monkeypatch.setattr(search_route, "answer_question", _ok)
    monkeypatch.setattr(search_route.per_minute_limiter, "limit", 2)
    assert client.post("/api/search", json=BODY).status_code == 200
    assert client.post("/api/search", json=BODY).status_code == 200
    r = client.post("/api/search", json=BODY)
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) >= 1
    assert "search limit" in r.json()["detail"]


def test_llm_failure_returns_friendly_error(setup):
    client, monkeypatch = setup

    def _fail(*_args, **_kwargs):
        raise LLMUnavailableError("The AI service is busy.", retry_after=30)

    monkeypatch.setattr(search_route, "answer_question", _fail)
    r = client.post("/api/search", json=BODY)
    assert r.status_code == 503
    assert r.json()["detail"] == "The AI service is busy."
    assert r.headers["Retry-After"] == "30"
