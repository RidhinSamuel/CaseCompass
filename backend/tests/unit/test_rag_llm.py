"""Unit tests for LLM-call resilience: provider errors become LLMUnavailableError."""
from types import SimpleNamespace

import httpx
import openai
import pytest

from app.services import rag

pytestmark = pytest.mark.unit

REQUEST = httpx.Request("POST", "https://llm.example/v1/chat/completions")
MESSAGES = [{"role": "user", "content": "q"}]


def _status_error(cls, code, headers=None):
    return cls("boom", response=httpx.Response(code, request=REQUEST, headers=headers), body=None)


class FakeClient:
    def __init__(self, outcome):
        self.calls = 0
        self.outcome = outcome
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **_kwargs):
        self.calls += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


@pytest.fixture()
def use_client(monkeypatch):
    monkeypatch.setattr(rag.settings, "gemini_api_key", "test-key")
    rag.llm_limiter.reset()

    def _use(outcome):
        client = FakeClient(outcome)
        monkeypatch.setattr(rag, "_get_client", lambda: client)
        return client

    yield _use
    rag.llm_limiter.reset()


def _reply(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def test_success_returns_stripped_text(use_client):
    use_client(_reply("  The answer.  "))
    assert rag._generate(MESSAGES) == "The answer."


def test_rate_limit_maps_to_503_with_retry_after(use_client):
    use_client(_status_error(openai.RateLimitError, 429, {"retry-after": "7"}))
    with pytest.raises(rag.LLMUnavailableError) as info:
        rag._generate(MESSAGES)
    assert info.value.status_code == 503
    assert info.value.retry_after == 7


def test_timeout_maps_to_503(use_client):
    use_client(openai.APITimeoutError(request=REQUEST))
    with pytest.raises(rag.LLMUnavailableError) as info:
        rag._generate(MESSAGES)
    assert info.value.status_code == 503
    assert "did not respond" in str(info.value)


def test_server_error_maps_to_503(use_client):
    use_client(_status_error(openai.InternalServerError, 503))
    with pytest.raises(rag.LLMUnavailableError) as info:
        rag._generate(MESSAGES)
    assert info.value.status_code == 503


def test_bad_request_maps_to_502(use_client):
    use_client(_status_error(openai.NotFoundError, 404))  # e.g. unknown model name
    with pytest.raises(rag.LLMUnavailableError) as info:
        rag._generate(MESSAGES)
    assert info.value.status_code == 502


def test_missing_api_key_is_reported_not_crashed(use_client, monkeypatch):
    client = use_client(_reply("unused"))
    monkeypatch.setattr(rag.settings, "gemini_api_key", None)
    with pytest.raises(rag.LLMUnavailableError):
        rag._generate(MESSAGES)
    assert client.calls == 0


def test_outgoing_calls_are_capped(use_client, monkeypatch):
    client = use_client(_reply("ok"))
    monkeypatch.setattr(rag.llm_limiter, "limit", 2)
    rag._generate(MESSAGES)
    rag._generate(MESSAGES)
    with pytest.raises(rag.LLMUnavailableError) as info:
        rag._generate(MESSAGES)
    assert info.value.status_code == 429
    assert client.calls == 2


def test_client_uses_configured_timeout_and_retries(monkeypatch):
    rag._get_client.cache_clear()
    monkeypatch.setattr(rag.settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(rag.settings, "llm_timeout_seconds", 12.0)
    monkeypatch.setattr(rag.settings, "llm_max_retries", 4)
    try:
        client = rag._get_client()
        assert client.timeout == 12.0
        assert client.max_retries == 4
    finally:
        rag._get_client.cache_clear()
