"""Independent retest of batch B1 (Redis): regression tests for the new defects T-B1-10, T-B1-11
and the reopened T-B1-6. Each `xfail(strict=True)` test states the behaviour the defect table
asks for and fails on the code as delivered; remove the marker when the fix lands.

The cosines next to the question pairs were measured with the app's own MiniLM embedder
(`docs/test-evidence/B1-retest/guard_attack.py`, `guard_attack.txt`); these pairs were written
by the retester, independently of the tester's and the developer's pairs.
"""
import uuid
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import search as search_route
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter
from app.core.redis_client import redis_gate
from app.db.session import get_db
from app.services import rag
from app.services.cache import QueryCache
from app.services.question_guard import may_share_answer
from tests.redis_support import axis, fake_client, make_hit, make_response
from tests.unit.test_b1_fixes import Counting

pytestmark = pytest.mark.unit

USER = str(uuid.uuid4())

# (first, second, cosine with the app's embedder): each pair needs a DIFFERENT answer, each is
# above the former default threshold 0.95, and each passes the wording guard today.
GUARD_PASSES_WRONG_PAIRS = [
    ("Must the tenant pay the security deposit?", "May the tenant pay the security deposit?", 0.9745),
    ("Can the employer terminate the contract?", "Must the employer terminate the contract?", 0.9596),
    ("Can the deposit be transferred to the tenant?", "Can the deposit be transferred from the tenant?", 0.9980),
    ("Is interest payable by the bank?", "Is interest payable to the bank?", 0.9904),
    ("Are the tenant and the guarantor liable for the arrears?",
     "Are the tenant or the guarantor liable for the arrears?", 0.9953),
    ("Are some of the claims time-barred?", "Are all of the claims time-barred?", 0.9874),
    ("Did he pay her rent?", "Did she pay his rent?", 0.9905),
    ("Has the tenant sued the landlord?", "Has the tenant been sued by the landlord?", 0.9832),
    ("Is the rent > 5000?", "Is the rent < 5000?", 0.9867),
    ("Is the account balance -500?", "Is the account balance 500?", 0.9732),
    ("Is the widow's share ½ of the estate?", "Is the widow's share ¼ of the estate?", 0.9819),
    ("Does section 12(a) apply to the lease?", "Does section 12(i) apply to the lease?", 0.9775),
    ("Why was the appeal dismissed?", "When was the appeal dismissed?", 0.9564),
    ("was the notice served in may 2021?", "was the notice served in 2021?", 0.9873),
]


# ---- T-B1-10: the wording guard is defeated by stop words and symbols ------------------------
@pytest.mark.xfail(strict=True, reason="T-B1-10: modal verbs, prepositions, conjunctions, "
                   "quantifiers, pronouns, wh-words, comparison signs, minus signs, fractions and "
                   "sub-clause letters are dropped before the guard compares the questions")
@pytest.mark.parametrize(("first", "second", "cos"), GUARD_PASSES_WRONG_PAIRS,
                         ids=[p[1][:40] for p in GUARD_PASSES_WRONG_PAIRS])
def test_the_guard_refuses_pairs_that_differ_only_in_a_stop_word_or_a_symbol(first, second, cos):
    assert cos >= 0.95  # the cosine alone would reuse the answer at the former default
    assert may_share_answer(first, second) is False


# ---- T-B1-6 (reopened) and T-B1-11: Redis time outside the budget, budget trips limits -------
@pytest.fixture()
def slow_stack(app, client, monkeypatch):
    """The search route with the real shared limiters (search per minute, per day, and the LLM
    cap that `answer_question` calls) and the cache, all on one Redis that answers in 60 ms:
    slower than a healthy Redis, but each cache call is inside QUERY_CACHE_BUDGET_MS (150)."""
    monkeypatch.setattr(settings, "query_cache_budget_ms", 150)
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 5.0)
    slow = Counting(fake_client(), delay=0.06)
    redis_gate.use_client(slow)
    cache = QueryCache(redis_gate)
    monkeypatch.setattr(search_route, "query_cache", cache)
    monkeypatch.setattr(search_route, "_has_unfinished_documents", lambda *_a, **_k: False)
    for limiter in (search_route.per_minute_limiter, search_route.per_day_limiter, rag.llm_limiter):
        monkeypatch.setattr(limiter, "limit", 1000)

    def answer(*_a, **k):  # what the real answer_question does before it calls the LLM
        assert rag.llm_limiter.hit("llm") is None
        return search_route.SearchResponse(query=k["query"], answer="A [1].", hits=[make_hit()])

    monkeypatch.setattr(search_route, "answer_question", answer)
    user = SimpleNamespace(id=uuid.UUID(USER), docs_version=0)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: None
    seen: list[int] = []
    original = cache.flush
    monkeypatch.setattr(cache, "flush", lambda ctx: (seen.append(slow.trips), original(ctx)))
    try:
        yield SimpleNamespace(client=client, slow=slow, seen=seen, cache=cache)
    finally:
        app.dependency_overrides.clear()
        redis_gate.reset()


@pytest.mark.xfail(strict=True, reason="T-B1-6 (reopened): the three shared rate-limit calls of "
                   "a miss (search per minute, per day, LLM cap) are outside the budget, so a "
                   "60 ms Redis adds 5 x 60 ms to every miss and never trips the budget")
def test_a_slow_redis_cannot_add_more_than_the_budget_to_a_search(slow_stack):
    r = slow_stack.client.post("/api/search", json={"query": "q"})
    assert r.headers["X-Cache"] == "miss"
    critical_path_trips = slow_stack.seen[0]  # Redis round trips before the response was sent
    assert critical_path_trips * 60 <= settings.query_cache_budget_ms


@pytest.mark.xfail(strict=True, reason="T-B1-11: when one search spends the cache's time budget "
                   "the cache trips the process-wide breaker, so the shared login, search and LLM "
                   "limits are counted per process for REDIS_COOLDOWN_SECONDS")
def test_spending_the_cache_budget_does_not_switch_shared_rate_limits_off(monkeypatch):
    monkeypatch.setattr(settings, "query_cache_budget_ms", 150)
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 5.0)
    redis_gate.use_client(Counting(fake_client(), delay=0.1))  # +100 ms: Redis is slow, not down
    try:
        cache = QueryCache(redis_gate)
        ctx = cache.begin(USER, None, "q", 5, 1)
        cache.fetch(ctx)
        cache.store(ctx, make_response(), axis())  # 200 ms: the cache's budget is spent
        assert ctx.over_budget is True
        login = SlidingWindowLimiter(5, 60, name="login-email-retest", gate=redis_gate)
        used_redis, _ = login._shared("someone@example.com", record=False)
        assert used_redis is True  # the login limit should stay shared across processes
    finally:
        redis_gate.reset()
