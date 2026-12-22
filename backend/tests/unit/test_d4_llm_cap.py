"""D4 / T-D4-5: the global LLM cap is not skipped when the search's Redis time budget is spent."""
import pytest

from app.core.rate_limit import SlidingWindowLimiter
from app.core.redis_client import redis_time_budget
from app.services import rag
from tests.redis_support import fake_client, gate_with
from tests.unit.test_b1_fixes import Counting

pytestmark = pytest.mark.unit


def test_llm_cap_counts_in_redis_even_when_the_request_budget_is_spent(monkeypatch):
    gate = gate_with(Counting(fake_client(), delay=0.06))
    cap = SlidingWindowLimiter(4, 60, name="llm-test", gate=gate)
    monkeypatch.setattr(rag, "llm_limiter", cap)
    monkeypatch.setattr(rag.settings, "gemini_api_key", "x")
    reply = type("R", (), {"choices": [type("C", (), {"message": type("M", (), {"content": "ok"})()})()]})()
    client = type("Cl", (), {"chat": type("Ch", (), {"completions": type("Co", (), {
        "create": staticmethod(lambda **_k: reply)})()})()})()
    monkeypatch.setattr(rag, "_get_client", lambda: client)
    with redis_time_budget(150) as budget:
        gate.call(lambda c: c.get("a"))
        gate.call(lambda c: c.get("a"))  # 120 ms spent: the next call would be skipped
        assert not budget.allows()
        assert rag._generate([{"role": "user", "content": "q"}]) == "ok"
    assert budget.skipped == 0
    key = cap._redis_key("llm")
    assert gate.call(lambda c: c.zcard(key)) == 1  # counted in Redis, shared with other processes
