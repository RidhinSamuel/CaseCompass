"""Developer tests for the B1 tester's defects T-B1-1, -2, -4, -6, -9: the wording guard, error
classification at the Redis gate, round trips, the per-search time budget, and per-user counters.
(The tester's own regression tests are in `test_b1_tester.py`.)"""
import json
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
import redis

from app.api.deps import get_current_user
from app.api.routes import search as search_route
from app.core.config import settings
from app.core.redis_client import RedisDataError, RedisUnavailableError, redis_gate
from app.db.session import get_db
from app.services.cache import QueryCache
from app.services.question_guard import may_share_answer
from tests.redis_support import DeadRedis, axis, fake_client, gate_with, make_hit, make_response

pytestmark = pytest.mark.unit

USER = str(uuid.uuid4())
PAIRS = json.loads(
    (Path(__file__).resolve().parents[3]
     / "docs/test-evidence/B1-tester/semantic-pairs.json").read_text()
)


# ---- T-B1-1: the wording guard ------------------------------------------------------------
@pytest.mark.parametrize("pair", PAIRS["different_answer_pairs"], ids=lambda p: p["q2"][:60])
def test_the_guard_refuses_every_one_of_the_testers_40_different_answer_pairs(pair):
    assert may_share_answer(pair["q1"], pair["q2"]) is False


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("What is the limitation period?", "what is the limitation period"),
        ("What is the limitation period?", "what is the limitation period ?"),
        ("What is the limitation period?", "What is the limitation periods"),
        ("Which claims did the commission accept?", "Which claim did the commission accept?"),
        ("What did Meera Raghavan claim?", "What did Meera Raghavan claim"),
    ],
)
def test_the_guard_lets_harmless_differences_through(a, b):
    assert may_share_answer(a, b) is True


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Is the builder liable?", "Is the builder not liable?"),
        ("Is the builder liable?", "Isn't the builder liable?"),
        ("What is due for flat 402?", "What is due for flat 204?"),
        ("What did Meera Raghavan claim?", "What did Coastline Builders claim?"),
        ("Who pays Meera Raghavan?", "Meera Raghavan pays who?"),
        ("What did the buyer pay the seller?", "What did the seller pay the buyer?"),
        ("Did the court award costs to the tenant?", "Did the court award costs against the tenant?"),
        ("What did the builder admit?", "What did the builder admit about interest?"),
        ("Is the claim time-barred?", "Is the claim not time-barred?"),
        ("", "Is the claim time-barred?"),
    ],
)
def test_the_guard_refuses_what_could_change_the_answer(a, b):
    assert may_share_answer(a, b) is False


def test_cosine_alone_is_never_enough_even_when_semantic_matching_is_on(monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.95)
    # T-A5-4: this test is about wording, not time. With the real 150 ms budget one slow Redis
    # call on a loaded machine opened the breaker and made `begin` return None (flaky).
    monkeypatch.setattr(settings, "query_cache_budget_ms", 60_000)
    cache = QueryCache(gate_with(fake_client()))
    stored = cache.begin(USER, None, "Is the builder liable for the delay in possession?", 5, 1)
    cache.store(stored, make_response(answer="Yes [1]."), axis())
    asked = cache.begin(USER, None, "Is the builder not liable for the delay in possession?", 5, 1)
    from tests.redis_support import unit_vec

    assert cache.get_semantic(asked, unit_vec(0.9959)) is None
    same = cache.begin(USER, None, "is the builder liable for the delay in possession", 5, 1)
    assert cache.get_semantic(same, unit_vec(0.9959)).answer == "Yes [1]."


# ---- T-B1-4: only an outage opens the breaker ---------------------------------------------
@pytest.mark.parametrize("error", [redis.ConnectionError, redis.TimeoutError, OSError])
def test_a_connection_error_or_timeout_opens_the_breaker(error):
    gate = gate_with(DeadRedis(error))
    with pytest.raises(RedisUnavailableError) as info:
        gate.call(lambda c: c.get("k"))
    assert not isinstance(info.value, RedisDataError)
    assert gate.cooling_down is True


@pytest.mark.parametrize(
    "error",
    [redis.ResponseError, redis.exceptions.OutOfMemoryError, ValueError, RuntimeError],
)
def test_a_data_error_fails_that_call_only_and_keeps_the_breaker_closed(error):
    dead = DeadRedis(error)
    gate = gate_with(dead)
    for _ in range(3):
        with pytest.raises(RedisDataError) as info:
            gate.call(lambda c: c.get("k"))
        assert info.value.__cause__ is None  # the original error text is dropped
    assert gate.cooling_down is False and dead.calls == 3


# ---- T-B1-6: round trips and the time budget ----------------------------------------------
class _Pipe:
    def __init__(self, owner, inner):
        self._owner, self._inner = owner, inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def execute(self, *a, **k):
        self._owner.trip()
        return self._inner.execute(*a, **k)


class Counting:
    """Counts round trips (a pipeline's execute is one) and can make each one slow."""

    def __init__(self, inner, delay=0.0):
        self._inner, self.trips, self.delay = inner, 0, delay

    def trip(self):
        self.trips += 1
        if self.delay:
            time.sleep(self.delay)

    def pipeline(self, *a, **k):
        return _Pipe(self, self._inner.pipeline(*a, **k))

    def __getattr__(self, name):
        attr = getattr(self._inner, name)
        if not callable(attr):
            return attr

        def call(*a, **k):
            self.trip()
            return attr(*a, **k)

        return call


@pytest.fixture()
def counting(monkeypatch):
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 5.0)
    client = Counting(fake_client())
    return SimpleNamespace(client=client, cache=QueryCache(gate_with(client)))


@pytest.mark.parametrize("semantic", [False, True])
def test_one_lookup_is_one_round_trip(counting, monkeypatch, semantic):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.95 if semantic else 1.0)
    ctx = counting.cache.begin(USER, None, "q", 5, 1)
    assert counting.client.trips == 0  # building the keys needs no Redis
    counting.cache.fetch(ctx)
    assert counting.client.trips == 1  # exact entry and semantic list together
    counting.cache.store(ctx, make_response(), axis())
    assert counting.client.trips == 2  # the store is one more


def test_counters_are_one_round_trip_for_all_events_of_a_search(counting):
    ctx = counting.cache.begin(USER, None, "q", 5, 1)
    ctx.events += ["miss", "store", "bad-value"]
    counting.cache.flush(ctx)
    assert counting.client.trips == 1 and ctx.events == []


def test_a_hit_costs_one_cache_round_trip_on_the_critical_path(counting, app, client, monkeypatch):
    user = SimpleNamespace(id=uuid.UUID(USER), docs_version=0)
    monkeypatch.setattr(search_route, "query_cache", counting.cache)
    monkeypatch.setattr(search_route, "_has_unfinished_documents", lambda *_a, **_k: False)
    monkeypatch.setattr(search_route, "embed_query", lambda _t: axis())
    monkeypatch.setattr(
        search_route, "answer_question",
        lambda *_a, **k: search_route.SearchResponse(query=k["query"], answer="A [1].",
                                                     hits=[make_hit()]),
    )
    monkeypatch.setattr(search_route.per_minute_limiter, "limit", 0)
    monkeypatch.setattr(search_route.per_day_limiter, "limit", 0)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: None
    try:
        client.post("/api/search", json={"query": "q"})  # miss: lookup, store, counters
        counting.client.trips = 0
        seen = []
        original = counting.cache.flush
        monkeypatch.setattr(
            counting.cache, "flush", lambda ctx: (seen.append(counting.client.trips), original(ctx))
        )
        r = client.post("/api/search", json={"query": "q"})
        assert r.headers["X-Cache"] == "hit"
        assert seen == [1]  # one trip before the response; the counters follow after it
        assert counting.client.trips == 2
    finally:
        app.dependency_overrides.clear()


def test_a_slow_redis_spends_the_budget_then_the_cache_skips_itself_and_the_gate_stays_closed(
    monkeypatch,
):
    monkeypatch.setattr(settings, "query_cache_budget_ms", 150)
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 5.0)
    slow = Counting(fake_client(), delay=0.1)  # +100 ms per reply, like the tester's proxy
    cache = QueryCache(gate_with(slow))
    ctx = cache.begin(USER, None, "q", 5, 1)
    cache.fetch(ctx)  # 100 ms: inside the budget
    assert ctx.over_budget is False and cache.cooling_down is False
    assert cache.store(ctx, make_response(), axis()) is True  # 200 ms in total: over budget
    assert ctx.over_budget is True and cache.cooling_down is True
    assert cache._gate.cooling_down is False  # T-B1-11: the limiters' breaker is untouched
    trips = slow.trips
    assert cache.fetch(ctx).unavailable is True  # the rest of this search skips the cache
    assert cache.store(ctx, make_response(), axis()) is False
    assert slow.trips == trips
    assert cache.begin(USER, None, "q", 5, 1) is None  # later searches bypass until the cooldown ends


def test_one_reply_slower_than_the_whole_budget_starts_the_cache_cooldown_at_once(monkeypatch):
    monkeypatch.setattr(settings, "query_cache_budget_ms", 50)
    cache = QueryCache(gate_with(Counting(fake_client(), delay=0.12)))
    ctx = cache.begin(USER, None, "q", 5, 1)
    assert cache.fetch(ctx).unavailable is False  # the answer that did arrive is still used
    assert ctx.over_budget is True and cache.cooling_down is True
    assert cache._gate.cooling_down is False


def test_a_fast_redis_never_trips_the_budget(counting, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_budget_ms", 2000)  # (not timing-flaky on a busy CI box)
    for i in range(20):
        ctx = counting.cache.begin(USER, None, f"q{i}", 5, 1)
        counting.cache.fetch(ctx)
        counting.cache.store(ctx, make_response(), axis())
        assert ctx.over_budget is False
    assert counting.cache._gate.cooling_down is False


def test_the_search_route_serves_normally_while_redis_is_slow_then_bypasses(
    app, client, monkeypatch
):
    monkeypatch.setattr(settings, "query_cache_budget_ms", 150)
    slow = Counting(fake_client(), delay=0.1)
    cache = QueryCache(gate_with(slow))
    user = SimpleNamespace(id=uuid.UUID(USER), docs_version=0)
    monkeypatch.setattr(search_route, "query_cache", cache)
    monkeypatch.setattr(search_route, "_has_unfinished_documents", lambda *_a, **_k: False)
    calls = []
    monkeypatch.setattr(
        search_route, "answer_question",
        lambda *_a, **k: (calls.append(1), search_route.SearchResponse(
            query=k["query"], answer="A [1].", hits=[make_hit()]))[1],
    )
    monkeypatch.setattr(search_route.per_minute_limiter, "limit", 0)
    monkeypatch.setattr(search_route.per_day_limiter, "limit", 0)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: None
    try:
        first = client.post("/api/search", json={"query": "q"})  # lookup 100 ms + store 100 ms
        assert first.status_code == 200 and first.headers["X-Cache"] == "miss"
        second = client.post("/api/search", json={"query": "q"})  # breaker is open now
        assert second.status_code == 200 and second.headers["X-Cache"] == "bypass"
        assert len(calls) == 2
    finally:
        app.dependency_overrides.clear()
        redis_gate.reset()


# ---- T-B1-2 through the route: a bump cannot be lost --------------------------------------
def test_a_delete_while_the_breaker_is_open_never_serves_the_deleted_answer(
    app, client, monkeypatch
):
    """The tester's sequence through the HTTP route: answer cached, a Redis stall opens the
    breaker, the document is deleted (Postgres version 0 -> 1) during the cooldown, Redis is
    healthy again: the next search must not see the old answer."""
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.2)
    user = SimpleNamespace(id=uuid.UUID(USER), docs_version=0)
    inner = fake_client()
    gate = gate_with(inner)
    cache = QueryCache(gate)
    monkeypatch.setattr(search_route, "query_cache", cache)
    monkeypatch.setattr(search_route, "_has_unfinished_documents", lambda *_a, **_k: False)
    answers = iter(["old text of the deleted document [1].", "fresh answer [1]."])
    monkeypatch.setattr(
        search_route, "answer_question",
        lambda *_a, **k: search_route.SearchResponse(
            query=k["query"], answer=next(answers), hits=[make_hit()]),
    )
    monkeypatch.setattr(search_route.per_minute_limiter, "limit", 0)
    monkeypatch.setattr(search_route.per_day_limiter, "limit", 0)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: None
    try:
        assert client.post("/api/search", json={"query": "q"}).json()["cache"] == "miss"
        gate.trip()  # a Redis stall opened the breaker
        user.docs_version += 1  # DELETE /api/documents/{id}: bumped in Postgres, Redis not told
        time.sleep(0.25)  # cooldown over, Redis healthy
        r = client.post("/api/search", json={"query": "q"})
        assert "old text" not in r.json()["answer"] and r.json()["cache"] == "miss"
    finally:
        app.dependency_overrides.clear()
        redis_gate.reset()
