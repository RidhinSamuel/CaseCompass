"""Independent tester, batch B1 (Redis): regression tests for the defects T-B1-1 to T-B1-5.

These were `xfail(strict=True)` tests that failed on the code as delivered; the developer fixed
the defects (status "Fixed, pending retest") and removed the markers. Where the fix changed an
API the test keeps its scenario and asserts the same behaviour through the new call (noted at
the test): the documents version now comes from Postgres and is passed to `begin`, so "a delete"
is a new version number, and the semantic list is only used when the owner switches it on.
The cosine values come from the real MiniLM embedder
(`docs/test-evidence/B1-tester/semantic-pairs.json`); unit tests cannot load the model, so the
vectors are built to have exactly those similarities.
"""
import time
import uuid
from types import SimpleNamespace

import pytest
import redis

from app.api.deps import get_current_user
from app.api.routes import search as search_route
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter
from app.core.redis_client import key_prefix, redis_gate
from app.db.session import get_db
from app.services.cache import QueryCache
from tests.redis_support import axis, fake_client, gate_with, make_hit, make_response, unit_vec

pytestmark = pytest.mark.unit

USER = str(uuid.uuid4())
USER_ROW = SimpleNamespace(id=uuid.UUID(USER), docs_version=0)

# (stored question, asked question, cosine measured with the app's embedder). Every pair needs a
# different answer; all of them are at or above the 0.95 default threshold.
WRONG_ANSWER_PAIRS = [
    ("Is the builder liable for the delay in possession?",
     "Is the builder not liable for the delay in possession?", 0.9959),
    ("What compensation must Coastline Builders pay Meera Raghavan?",
     "What compensation must Meera Raghavan pay Coastline Builders?", 0.9895),
    ("What must be paid within 30 days?", "What must be paid after 30 days?", 0.9799),
    ("Was the force majeure defence accepted?", "Was the force majeure defence rejected?", 0.957),
]


class _Pipeline:
    def __init__(self):
        self.vec = axis()
        self.llm_calls = 0

    def answer_question(self, _db, *, user_id, query, case_id=None, top_k=5, query_vec=None):
        self.llm_calls += 1
        return search_route.SearchResponse(
            query=query, answer=f"Answer for: {query}", hits=[make_hit()]
        )

    def embed_query(self, _text):
        return list(self.vec)


@pytest.fixture()
def api(app, client, monkeypatch):
    pipe = _Pipeline()
    monkeypatch.setattr(search_route, "answer_question", pipe.answer_question)
    monkeypatch.setattr(search_route, "embed_query", pipe.embed_query)
    monkeypatch.setattr(search_route, "_has_unfinished_documents", lambda *_a, **_k: False)
    app.dependency_overrides[get_current_user] = lambda: USER_ROW
    app.dependency_overrides[get_db] = lambda: None
    redis_gate.use_client(fake_client())
    monkeypatch.setattr(search_route.per_minute_limiter, "limit", 0)
    monkeypatch.setattr(search_route.per_day_limiter, "limit", 0)
    yield SimpleNamespace(client=client, pipe=pipe)
    app.dependency_overrides.clear()


# ---- T-B1-1: a semantic hit answers a different question ------------------------------------
# Fixed twice over: the default threshold is now 1.0 (semantic matching off), and when the owner
# switches it on (0.95 here, the old default) a lexical guard must also agree.
@pytest.mark.parametrize(("stored", "asked", "cos"), WRONG_ANSWER_PAIRS)
def test_a_question_that_needs_another_answer_is_never_a_semantic_hit(api, stored, asked, cos):
    api.pipe.vec = axis()
    api.client.post("/api/search", json={"query": stored})
    api.pipe.vec = unit_vec(cos)
    r = api.client.post("/api/search", json={"query": asked})
    assert r.status_code == 200
    assert r.json()["cache"] != "semantic-hit"
    assert r.json()["answer"] == f"Answer for: {asked}"


@pytest.mark.parametrize(("stored", "asked", "cos"), WRONG_ANSWER_PAIRS)
def test_even_with_semantic_matching_on_at_0_95_the_wrong_answer_is_not_reused(
    api, monkeypatch, stored, asked, cos
):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.95)
    api.pipe.vec = axis()
    api.client.post("/api/search", json={"query": stored})
    api.pipe.vec = unit_vec(cos)
    r = api.client.post("/api/search", json={"query": asked})
    assert r.json()["cache"] != "semantic-hit"
    assert r.json()["answer"] == f"Answer for: {asked}"


def test_the_default_is_exact_repeats_only():
    assert settings.query_cache_semantic_threshold == 1.0
    assert QueryCache(gate_with(fake_client())).semantic_enabled is False


# ---- T-B1-2: a lost version bump keeps deleted text in the cache ----------------------------
class _FlakyOnce:
    """A real (fake) Redis that fails the first command after `trip()` with a timeout."""

    def __init__(self, inner):
        self._inner = inner
        self._fail_next = False

    def trip(self):
        self._fail_next = True

    def __getattr__(self, name):
        attr = getattr(self._inner, name)
        if not callable(attr):
            return attr

        def call(*a, **k):
            if self._fail_next:
                self._fail_next = False
                raise redis.TimeoutError("one slow reply")
            return attr(*a, **k)

        return call


def test_a_delete_after_one_redis_timeout_still_invalidates(monkeypatch):
    """The delete bumps `users.docs_version` in Postgres (version 1 -> 2), which no Redis outage
    can lose; the cache key of the next search carries version 2."""
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.2)
    flaky = _FlakyOnce(fake_client())
    cache = QueryCache(gate_with(flaky))
    ctx = cache.begin(USER, None, "settlement figure?", 5, 1)
    assert cache.store(ctx, make_response(answer="Forty lakh [1]."), axis())
    flaky.trip()
    cache.stats(USER)  # any Redis call that times out: the breaker opens for the cooldown
    # The user deletes the document now: Postgres says version 2, whatever Redis is doing.
    time.sleep(0.25)
    again = cache.begin(USER, None, "settlement figure?", 5, 2)
    assert again is None or cache.get_exact(again) is None


class _NoEvictionFull:
    """Redis with `maxmemory-policy noeviction` at its limit: reads work, writes fail."""

    WRITES = {"set", "lpush", "ltrim", "expire", "hincrby", "pipeline", "register_script"}

    def __init__(self, inner):
        self._inner = inner
        self.full = False

    def __getattr__(self, name):
        if self.full and name in self.WRITES:
            def oom(*_a, **_k):
                raise redis.exceptions.OutOfMemoryError("command not allowed when used memory > 'maxmemory'")
            return oom
        return getattr(self._inner, name)


def test_a_full_redis_that_refuses_writes_does_not_serve_the_old_answer(monkeypatch):
    """Redis refuses writes (noeviction, full) but serves reads. The delete no longer writes to
    Redis at all (it bumps the Postgres version), so the old entry is simply not looked up."""
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.0)
    store = _NoEvictionFull(fake_client())
    cache = QueryCache(gate_with(store))
    ctx = cache.begin(USER, None, "settlement figure?", 5, 1)
    assert cache.store(ctx, make_response(answer="Forty lakh [1]."), axis())
    store.full = True
    again = cache.begin(USER, None, "settlement figure?", 5, 2)  # after the delete
    assert again is None or cache.get_exact(again) is None


# ---- T-B1-3: semantic entries outlive QUERY_CACHE_TTL_SECONDS --------------------------------
def test_a_semantic_entry_is_not_served_after_its_ttl(monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.95)  # semantic matching on
    monkeypatch.setattr(settings, "query_cache_ttl_seconds", 1)
    cache = QueryCache(gate_with(fake_client()))
    old = cache.begin(USER, None, "old question", 5, 1)
    cache.store(old, make_response(answer="OLD"), axis())
    time.sleep(0.7)
    newer = cache.begin(USER, None, "another question", 5, 1)
    cache.store(newer, make_response(answer="NEW"), unit_vec(0.0))
    time.sleep(0.6)  # the old entry is 1.3 s old: past its 1 s TTL
    assert cache.get_exact(cache.begin(USER, None, "old question", 5, 1)) is None
    assert cache.get_semantic(old, axis()) is None


# ---- T-B1-4: a bad value or a wrong key type is treated as an outage -------------------------
@pytest.mark.parametrize(
    "poison",
    ["wrong type at the semantic key", "bad version value", "wrong type at the exact key"],
)
def test_a_poisoned_key_does_not_switch_shared_rate_limits_off(poison):
    rc = fake_client()
    gate = gate_with(rc)
    cache = QueryCache(gate)
    limiter = SlidingWindowLimiter(5, 60, name="t-b1-4", gate=gate)
    if poison == "bad version value":
        # (the cache no longer keeps a version in Redis; a planted key must still be harmless)
        rc.set(f"{key_prefix()}qcv:{USER}", "x" * 100)
        ctx = cache.begin(USER, None, "q", 5, 1)
        cache.get_exact(ctx)
    elif poison == "wrong type at the exact key":
        ctx = cache.begin(USER, None, "q", 5, 1)
        rc.rpush(ctx.exact_key, "a list")
        cache.get_exact(ctx)
    else:
        ctx = cache.begin(USER, None, "q", 5, 1)
        rc.set(ctx.semantic_key, "not a list")
        cache.get_semantic(ctx, axis())
    used_redis, _ = limiter._shared("someone", record=False)
    assert used_redis


# ---- T-B1-5: the counters hash has no TTL ---------------------------------------------------
def test_every_key_the_cache_writes_has_a_ttl(monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.95)  # also the list key
    rc = fake_client()
    cache = QueryCache(gate_with(rc))
    ctx = cache.begin(USER, None, "q", 5, 1)
    cache.store(ctx, make_response(), axis())
    cache.record_events(USER, ["hit", "miss"])
    SlidingWindowLimiter(3, 60, name="t-b1-5", gate=gate_with(rc)).hit("k")
    immortal = [k for k in rc.scan_iter("*") if rc.ttl(k) == -1]
    assert immortal == []
