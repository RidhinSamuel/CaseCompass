"""Functional (real Postgres + pgvector + real Redis): the query cache and shared limits.

The embedder is a deterministic bag-of-words hash and the LLM is a counting fake; everything
else is real: the HTTP routes, the ingest worker function, hybrid retrieval in SQL, Redis.

Needs RUN_FUNCTIONAL_TESTS=1, a migrated Postgres and a Redis reachable through REDIS_URL
(CI starts one as a service container). The "Redis killed" test starts its own `redis-server`
on a free port so it can kill it; it is skipped when that binary is not installed.
"""
import hashlib
import math
import os
import re
import shutil
import socket
import subprocess
import time
import uuid

import pytest
import redis as redis_lib
from sqlalchemy import delete, select, text

from app.api.routes import auth as auth_route
from app.api.routes import documents as documents_route
from app.api.routes import search as search_route
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter, hit_all
from app.core.redis_client import RedisGate, redis_gate
from app.db.session import SessionLocal
from app.models.user import User
from app.services import rag
from app.services.cache import query_cache
from app.workers import ingest_worker as worker

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]

DIM = 384
BASE_QUESTION = "what rate of compensation applies to the builder for delay in handing possession"
# Semantic matching is OFF by default (T-B1-1). These tests that need it switch it on with the
# threshold below. REPHRASED only adds the article "the" (and the guard, since D4, compares every
# other word, so "what is the rate" would be a miss); ONE_WORD_MORE adds a content word, which
# it refuses.
SEMANTIC_ON = 0.9
REPHRASED = BASE_QUESTION.replace("for delay", "for the delay")
ONE_WORD_MORE = BASE_QUESTION.replace("what rate", "what exact rate")


def _embed(text: str) -> list[float]:
    """Deterministic bag-of-words embedding: similar wording gives a similar vector."""
    vec = [0.0] * DIM
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        vec[int(hashlib.sha256(word.encode()).hexdigest(), 16) % DIM] += 1.0
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="module")
def redis_url():
    url = settings.redis_url or os.getenv("REDIS_URL", "")
    if not url:
        pytest.skip("REDIS_URL is not set")
    try:
        redis_lib.Redis.from_url(url, socket_connect_timeout=1).ping()
    except redis_lib.RedisError:
        pytest.skip("Redis is not reachable")
    return url


class Llm:
    """Counts calls; the answer quotes the first passage so stale text would be visible."""

    def __init__(self):
        self.calls = 0

    def __call__(self, messages):
        self.calls += 1
        body = messages[-1]["content"]
        match = re.search(r'<passage id="1">\n(.*?)\n</passage>', body, re.S)
        # ends with a [1] citation: the answer post-check (rag.check_answer) drops uncited answers
        return "ANSWER " + (match.group(1) if match else "none") + " [1]"


@pytest.fixture()
def env(client, redis_url, monkeypatch):
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()
    monkeypatch.setattr(settings, "redis_url", redis_url)
    monkeypatch.setattr(settings, "rerank_enabled", False)
    monkeypatch.setattr(settings, "search_rate_limit_per_minute", 0)
    monkeypatch.setattr(settings, "search_rate_limit_per_day", 0)
    monkeypatch.setattr(settings, "gemini_api_key", "fake")
    search_route.per_minute_limiter.limit = 0
    search_route.per_day_limiter.limit = 0
    monkeypatch.setattr(rag.llm_limiter, "limit", 0)
    redis_gate.reset()
    redis_gate.call(lambda c: [c.delete(k) for k in c.scan_iter("cc:*")])
    query_cache.counts.clear()
    query_cache._user_counts.clear()
    llm = Llm()
    monkeypatch.setattr(rag, "_generate", llm)
    monkeypatch.setattr(rag, "embed_query", _embed)
    monkeypatch.setattr(search_route, "embed_query", _embed)
    monkeypatch.setattr(worker, "embed_texts", lambda texts: [_embed(t) for t in texts])
    monkeypatch.setattr(worker, "chunk_text", lambda text: [p for p in text.split("\n\n") if p])
    published: list = []

    async def fake_publish(msg):
        published.append(msg)

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)

    users: list[str] = []

    def new_user():
        email = f"b1-{uuid.uuid4().hex}@example.com"
        users.append(email)
        assert client.post("/api/auth/register",
                           json={"email": email, "password": "supersecret"}).status_code == 201
        token = client.post("/api/auth/login",
                            data={"username": email, "password": "supersecret"}).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def add_document(headers, text, case_id="CASE-1", ingest=True):
        r = client.post("/api/documents", headers=headers,
                        json={"title": "Doc", "raw_text": text, "case_id": case_id})
        assert r.status_code == 201, r.text
        doc_id = r.json()["id"]
        if ingest:
            assert worker.process_document(uuid.UUID(doc_id)) == "ingested"
        return doc_id

    def search(headers, query=BASE_QUESTION, **extra):
        r = client.post("/api/search", headers=headers,
                        json={"query": query, "case_id": "CASE-1", **extra})
        assert r.status_code == 200, r.text
        return r

    class Env:
        pass

    e = Env()
    e.client, e.llm, e.new_user, e.add_document, e.search = client, llm, new_user, add_document, search
    e.published = published
    yield e
    redis_gate.reset()
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email.in_(users)))
        db.commit()


POSSESSION = ("The builder shall pay compensation at nine percent per annum for delay in "
              "handing possession of the flat to the buyer.")


def test_second_identical_search_is_a_hit_and_skips_the_llm(env):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    first, second = env.search(me), env.search(me)
    assert first.headers["X-Cache"] == "miss" and second.headers["X-Cache"] == "hit"
    assert env.llm.calls == 1
    assert first.json()["answer"] == second.json()["answer"]
    assert first.json()["hits"] == second.json()["hits"]
    assert "nine percent" in second.json()["answer"]


def test_by_default_a_reworded_question_is_a_miss(env):
    assert settings.query_cache_semantic_threshold == 1.0
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    assert env.search(me, REPHRASED).headers["X-Cache"] == "miss"
    assert env.llm.calls == 2


def test_rephrased_question_is_a_semantic_hit(env, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", SEMANTIC_ON)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    r = env.search(me, REPHRASED)
    assert r.headers["X-Cache"] == "semantic-hit" and env.llm.calls == 1
    unrelated = env.search(me, "who is liable for the damaged roof of the leased warehouse")
    assert unrelated.headers["X-Cache"] == "miss"


def test_a_content_word_more_is_not_reused_even_when_semantic_matching_is_on(env, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", SEMANTIC_ON)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    assert env.search(me, ONE_WORD_MORE).headers["X-Cache"] == "miss"  # the wording guard
    assert env.llm.calls == 2


def test_semantic_matching_can_be_switched_off(env, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 1.0)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    assert env.search(me, REPHRASED).headers["X-Cache"] == "miss"
    assert env.search(me).headers["X-Cache"] == "hit"


def test_upload_invalidates_and_new_text_appears(env):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    assert env.search(me).headers["X-Cache"] == "hit"
    env.add_document(
        me, "The tribunal increased the compensation for delay in handing possession of "
            "the flat to the buyer to twelve percent per annum.")
    r = env.search(me)
    assert r.headers["X-Cache"] == "miss"
    texts = " ".join(h["content"] for h in r.json()["hits"])
    assert "twelve percent" in texts and "nine percent" in texts


def test_delete_invalidates_and_deleted_text_is_gone(env):
    me = env.new_user()
    keep = env.add_document(me, "Interest on late payment accrues at six percent per annum.")
    gone = env.add_document(me, POSSESSION)
    before = env.search(me)
    assert "nine percent" in str(before.json()["hits"])
    assert env.client.delete(f"/api/documents/{gone}", headers=me).status_code == 204
    after = env.search(me)
    assert after.headers["X-Cache"] == "miss"
    assert "nine percent" not in str(after.json())
    assert keep


def test_documents_still_ingesting_block_caching_until_the_worker_finishes(env):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    pending = env.add_document(me, "A second judgment about delay in handing possession of the "
                                   "flat to the buyer: compensation was raised.", ingest=False)
    assert env.search(me).headers["X-Cache"] == "miss"
    assert env.search(me).headers["X-Cache"] == "miss"  # nothing stored while pending
    assert worker.process_document(uuid.UUID(pending)) == "ingested"  # the worker bumps too
    assert env.search(me).headers["X-Cache"] == "miss"
    assert env.search(me).headers["X-Cache"] == "hit"
    assert env.llm.calls == 3


def test_another_user_never_gets_a_hit_and_never_sees_the_text(env):
    alice, bob = env.new_user(), env.new_user()
    env.add_document(alice, POSSESSION)
    env.add_document(bob, "Bob's own document about rent at four percent per annum.")
    env.search(alice)
    assert env.search(alice).headers["X-Cache"] == "hit"
    from_bob = env.search(bob)
    assert from_bob.headers["X-Cache"] == "miss"
    assert "nine percent" not in str(from_bob.json())
    assert env.search(bob, REPHRASED).headers["X-Cache"] in ("miss", "hit", "semantic-hit")
    assert "nine percent" not in str(env.search(bob, REPHRASED).json())


def test_not_found_answers_and_empty_retrievals_are_never_cached(env):
    me = env.new_user()
    assert env.search(me).headers["X-Cache"] == "miss"  # no documents: empty retrieval
    assert env.search(me).headers["X-Cache"] == "miss"
    env.add_document(me, POSSESSION)
    rag._generate = lambda messages: "I could not find that in your documents."
    try:
        assert env.search(me).headers["X-Cache"] == "miss"
        assert env.search(me).headers["X-Cache"] == "miss"
    finally:
        rag._generate = env.llm


def test_llm_error_is_not_cached(env, monkeypatch):
    me = env.new_user()
    env.add_document(me, POSSESSION)

    def boom(_messages):
        raise rag.LLMUnavailableError("The AI service is busy.", retry_after=5)

    monkeypatch.setattr(rag, "_generate", boom)
    assert env.client.post("/api/search", headers=me,
                           json={"query": BASE_QUESTION, "case_id": "CASE-1"}).status_code == 503
    monkeypatch.setattr(rag, "_generate", env.llm)
    assert env.search(me).headers["X-Cache"] == "miss"
    assert env.search(me).headers["X-Cache"] == "hit"


def test_entries_have_a_ttl_and_keys_hold_no_question_text(env):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    keys = redis_gate.call(lambda c: sorted(c.scan_iter("cc:*:qc*")))
    assert keys
    for key in keys:
        assert "compensation" not in key and "builder" not in key and "CASE-1" not in key
    exact = [k for k in keys if ":qc:" in k]
    ttl = redis_gate.call(lambda c: c.ttl(exact[0]))
    assert 0 < ttl <= settings.query_cache_ttl_seconds


def test_poisoned_value_in_real_redis_is_a_miss(env):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    (exact,) = redis_gate.call(lambda c: [k for k in c.scan_iter("cc:*:qc:*")])
    redis_gate.call(lambda c: c.set(exact, '{"v":1,"user_id":"someone else"}'))
    monkey = settings.query_cache_semantic_threshold
    settings.query_cache_semantic_threshold = 1.0
    try:
        assert env.search(me).headers["X-Cache"] == "miss"
    finally:
        settings.query_cache_semantic_threshold = monkey


def test_cache_endpoint_counts_what_happened(env, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", SEMANTIC_ON)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    env.search(me)
    env.search(me, REPHRASED)
    body = env.client.get("/api/system/cache", headers=me).json()
    assert body["hits"] == 1 and body["semantic_hits"] == 1 and body["misses"] == 1
    assert body["redis"] == "up" and body["scope"] == "all processes"


def test_ready_reports_redis_and_stays_200(env):
    r = env.client.get("/ready")
    assert r.status_code == 200 and r.json()["redis"] == "up"


# ---- Redis stopped mid-run -----------------------------------------------------------------


def test_redis_unreachable_search_and_ready_still_work(env, monkeypatch):
    """A port nothing listens on: the real connection-refused path, no mocks."""
    me = env.new_user()
    env.add_document(me, POSSESSION)
    assert env.search(me).headers["X-Cache"] == "miss"
    monkeypatch.setattr(settings, "redis_url", f"redis://127.0.0.1:{_free_port()}/0")
    redis_gate.reset()
    started = time.monotonic()
    r = env.search(me)
    assert r.headers["X-Cache"] == "bypass" and "nine percent" in r.json()["answer"]
    assert time.monotonic() - started < 2
    ready = env.client.get("/ready")
    assert ready.status_code == 200 and ready.json()["redis"] == "down"


@pytest.mark.skipif(shutil.which("redis-server") is None, reason="redis-server is not installed")
def test_redis_killed_mid_run_still_serves_searches(env, monkeypatch, tmp_path):
    port = _free_port()
    proc = subprocess.Popen(
        ["redis-server", "--port", str(port), "--save", "", "--appendonly", "no",
         "--dir", str(tmp_path)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        url = f"redis://127.0.0.1:{port}/0"
        for _ in range(50):
            try:
                redis_lib.Redis.from_url(url, socket_connect_timeout=0.2).ping()
                break
            except redis_lib.RedisError:
                time.sleep(0.1)
        monkeypatch.setattr(settings, "redis_url", url)
        redis_gate.reset()
        me = env.new_user()
        env.add_document(me, POSSESSION)
        assert env.search(me).headers["X-Cache"] == "miss"
        assert env.search(me).headers["X-Cache"] == "hit"
        proc.kill()  # kill -9 while the app is running
        proc.wait()
        for _ in range(3):  # the first call after the kill pays the timeout once, then skips
            r = env.search(me)
            assert r.status_code == 200 and "nine percent" in r.json()["answer"]
            assert r.headers["X-Cache"] == "bypass"
        ready = env.client.get("/ready").json()
        assert ready["status"] == "ready" and ready["redis"] == "down"
        # uploads and deletes still work with Redis dead
        extra = env.add_document(me, "Another passage about delay in handing possession.")
        assert env.client.delete(f"/api/documents/{extra}", headers=me).status_code == 204
        # Redis comes back (empty): the cache works again
        proc = subprocess.Popen(
            ["redis-server", "--port", str(port), "--save", "", "--appendonly", "no",
             "--dir", str(tmp_path)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        time.sleep(settings.redis_cooldown_seconds + 0.5)
        assert env.search(me).headers["X-Cache"] == "miss"
        assert env.search(me).headers["X-Cache"] == "hit"
    finally:
        proc.kill()
        proc.wait()


# ---- shared rate limits --------------------------------------------------------------------


def test_two_limiter_instances_share_one_real_redis(env):
    name = f"b1-{uuid.uuid4().hex[:8]}"
    a = SlidingWindowLimiter(3, 30, name=name, gate=RedisGate())
    b = SlidingWindowLimiter(3, 30, name=name, gate=RedisGate())
    outcomes = [x.hit("user-1") for x in (a, b, a, b, a)]
    assert outcomes[:3] == [None, None, None]
    assert outcomes[3] is not None and outcomes[4] is not None
    assert 0 < outcomes[3] <= 30
    a.reset()


def test_search_limit_is_enforced_through_redis(env, monkeypatch):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    search_route.per_minute_limiter.limit = 2
    search_route.per_minute_limiter.reset()
    try:
        assert env.client.post("/api/search", headers=me, json={"query": "a b c"}).status_code == 200
        assert env.client.post("/api/search", headers=me, json={"query": "a b d"}).status_code == 200
        r = env.client.post("/api/search", headers=me, json={"query": "a b e"})
        assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    finally:
        search_route.per_minute_limiter.limit = 0
        search_route.per_minute_limiter.reset()


# ---- T-B1-2: the documents version lives in Postgres ----------------------------------------


def _version(*, user_id):
    with SessionLocal() as db:
        return db.scalar(select(User.docs_version).where(User.id == user_id))


def _me(env, headers):
    return uuid.UUID(env.client.get("/api/auth/me", headers=headers).json()["id"])


def test_upload_ingest_retry_and_delete_each_bump_the_users_version_in_postgres(env):
    me = env.new_user()
    uid = _me(env, me)
    v0 = _version(user_id=uid)
    doc = env.add_document(me, POSSESSION, ingest=False)  # upload
    v1 = _version(user_id=uid)
    assert v1 == v0 + 1
    assert worker.process_document(uuid.UUID(doc)) == "ingested"  # ingestion finishes
    v2 = _version(user_id=uid)
    assert v2 == v1 + 1
    with SessionLocal() as db:  # make it a failed document, then retry it
        db.execute(text("UPDATE documents SET status = 'failed' WHERE id = :i"), {"i": doc})
        db.commit()
    assert env.client.post(f"/api/documents/{doc}/retry", headers=me).status_code == 200
    v3 = _version(user_id=uid)
    assert v3 == v2 + 1
    assert env.client.delete(f"/api/documents/{doc}", headers=me).status_code == 204
    assert _version(user_id=uid) == v3 + 1
    # a refused delete (not found) or a refused retry changes nothing
    before = _version(user_id=uid)
    assert env.client.delete(f"/api/documents/{uuid.uuid4()}", headers=me).status_code == 404
    assert _version(user_id=uid) == before


def test_another_users_version_is_untouched(env):
    a, b = env.new_user(), env.new_user()
    vb = _version(user_id=_me(env, b))
    env.add_document(a, POSSESSION)
    assert _version(user_id=_me(env, b)) == vb


def test_a_delete_while_the_breaker_is_open_never_serves_the_deleted_text(env, monkeypatch):
    """T-B1-2 (a): Redis stalls and the breaker opens; the user deletes the document; Redis is
    healthy again: the next search must not be a hit with the deleted text."""
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.3)
    me = env.new_user()
    keep = env.add_document(me, "Interest on late payment accrues at six percent per annum.")
    gone = env.add_document(me, POSSESSION)
    assert "nine percent" in str(env.search(me).json())
    assert env.search(me).headers["X-Cache"] == "hit"
    redis_gate.trip()  # the stall: breaker open, Redis is not told about anything now
    assert env.client.delete(f"/api/documents/{gone}", headers=me).status_code == 204
    time.sleep(0.4)  # cooldown over
    after = env.search(me)
    assert after.headers["X-Cache"] == "miss" and "nine percent" not in str(after.json())
    assert keep


@pytest.mark.skipif(shutil.which("redis-server") is None, reason="redis-server is not installed")
def test_a_full_noeviction_redis_never_serves_a_deleted_or_missing_document(
    env, monkeypatch, tmp_path
):
    """T-B1-2 (b): Redis at maxmemory with the default noeviction policy refuses writes but
    serves reads. Deleted text must not come back, and a newly uploaded document must be found."""
    port = _free_port()
    proc = subprocess.Popen(
        ["redis-server", "--port", str(port), "--save", "", "--appendonly", "no",
         "--maxmemory", "2mb", "--maxmemory-policy", "noeviction", "--dir", str(tmp_path)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        url = f"redis://127.0.0.1:{port}/0"
        for _ in range(50):
            try:
                redis_lib.Redis.from_url(url, socket_connect_timeout=0.2).ping()
                break
            except redis_lib.RedisError:
                time.sleep(0.1)
        monkeypatch.setattr(settings, "redis_url", url)
        monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.0)
        redis_gate.reset()
        me = env.new_user()
        gone = env.add_document(me, POSSESSION)
        assert env.search(me).headers["X-Cache"] == "miss"
        assert env.search(me).headers["X-Cache"] == "hit"
        filler = redis_lib.Redis.from_url(url)
        with pytest.raises(redis_lib.exceptions.OutOfMemoryError):
            for i in range(100000):  # fill it until Redis refuses writes
                filler.set(f"filler:{i}", "x" * 4096)
        assert env.client.delete(f"/api/documents/{gone}", headers=me).status_code == 204
        after = env.search(me)
        assert "nine percent" not in str(after.json())
        assert after.headers["X-Cache"] != "hit"
        env.add_document(me, "The tribunal fixed compensation for delay in handing possession "
                             "of the flat at twelve percent per annum.")
        again = env.search(me)
        assert "twelve percent" in str(again.json()) and again.headers["X-Cache"] != "hit"
    finally:
        proc.kill()
        proc.wait()


# ---- T-B1-4 / T-B1-5 / T-B1-9 against a real Redis --------------------------------------------


def test_a_poisoned_key_does_not_switch_shared_rate_limits_off(env):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    (exact,) = redis_gate.call(lambda c: [k for k in c.scan_iter("cc:*:qc:*")])
    redis_gate.call(lambda c: (c.delete(exact), c.lpush(exact, "a list")))
    env.search(me)  # WRONGTYPE on the exact key: a miss, not an outage
    assert redis_gate.cooling_down is False
    limiter = SlidingWindowLimiter(3, 30, name=f"b1-{uuid.uuid4().hex[:8]}", gate=redis_gate)
    used_redis, _ = limiter._shared("someone", record=False)
    assert used_redis is True
    limiter.reset()


def test_every_key_the_cache_and_the_limiters_write_has_a_ttl(env, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", SEMANTIC_ON)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    env.search(me)
    env.search(me, REPHRASED)
    keys = redis_gate.call(lambda c: list(c.scan_iter("cc:*")))
    assert any(":qcm:" in k for k in keys) and any(":qcs:" in k for k in keys)
    ttls = {k: redis_gate.call(lambda c, k=k: c.ttl(k)) for k in keys}
    assert all(t > 0 for t in ttls.values()), ttls


def test_the_cache_endpoint_shows_only_the_callers_own_counters(env):
    alice, bob = env.new_user(), env.new_user()
    env.add_document(alice, POSSESSION)
    env.search(alice)
    env.search(alice)
    seen_by_bob = env.client.get("/api/system/cache", headers=bob).json()
    assert (seen_by_bob["hits"], seen_by_bob["misses"], seen_by_bob["stored"]) == (0, 0, 0)
    seen_by_alice = env.client.get("/api/system/cache", headers=alice).json()
    assert (seen_by_alice["hits"], seen_by_alice["misses"], seen_by_alice["stored"]) == (1, 1, 1)
    assert redis_gate.call(lambda c: list(c.scan_iter("cc:*:qcm"))) == []  # no global hash


# ---- migration 0006 -----------------------------------------------------------------------


def test_migration_0006_adds_the_column_and_roundtrips():
    from alembic.config import Config

    from alembic import command

    base = os.path.join(os.path.dirname(__file__), "..", "..")
    cfg = Config(os.path.join(base, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(base, "alembic"))
    email = f"b1-mig-{uuid.uuid4().hex}@example.com"
    try:
        command.downgrade(cfg, "0005_refresh_tokens")
        with SessionLocal() as db:
            cols = {r[0] for r in db.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_name='users'"))}
            assert "docs_version" not in cols
            db.execute(text("INSERT INTO users (id, email, hashed_password, is_active) "
                            "VALUES (gen_random_uuid(), :e, 'x', true)"), {"e": email})
            db.commit()
        command.upgrade(cfg, "head")
        with SessionLocal() as db:
            assert db.scalar(text("SELECT docs_version FROM users WHERE email = :e"),
                             {"e": email}) == 0  # existing users start at 0
            info = db.execute(text(
                "SELECT is_nullable, column_default FROM information_schema.columns "
                "WHERE table_name='users' AND column_name='docs_version'")).one()
            assert info[0] == "NO" and info[1] == "0"
        command.downgrade(cfg, "0005_refresh_tokens")
        command.upgrade(cfg, "head")
    finally:
        command.upgrade(cfg, "head")
        with SessionLocal() as db:
            db.execute(delete(User).where(User.email == email))
            db.commit()


def test_limit_holds_when_the_breaker_closes_in_the_middle_of_a_window(env, monkeypatch):
    """D7 (CI flake in test_rate_limits: counts exactly doubled). The query cache trips the shared
    breaker when one request spends more than QUERY_CACHE_BUDGET_MS on Redis (easy on a loaded
    runner). The limiter then counts in process; when the breaker closes it used to start from an
    empty Redis count and allow `limit` more hits in the same window (2 x limit in total)."""
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.4)
    limiter = SlidingWindowLimiter(3, 30, name=f"d7-{uuid.uuid4().hex[:8]}", gate=redis_gate)
    try:
        redis_gate.trip()  # a cache lookup was too slow: Redis is skipped for 0.4 s
        local = [limiter.hit("u") for _ in range(5)]
        assert local[:3] == [None] * 3 and local[3] is not None  # counted in process
        time.sleep(0.5)  # breaker closed, Redis answers again
        after = [limiter.hit("u") for _ in range(3)]
        assert all(w is not None and 0 < w <= 30 for w in after), after
        assert limiter.check("u") is not None
    finally:
        limiter.reset()


def test_a_hit_counted_in_redis_still_counts_when_redis_is_back_after_a_fallback(env):
    limiter = SlidingWindowLimiter(2, 30, name=f"d7-{uuid.uuid4().hex[:8]}", gate=redis_gate)
    try:
        assert limiter.hit("u") is None  # in Redis
        assert limiter.hit("u") is None
        assert limiter.hit("u") is not None
    finally:
        limiter.reset()


def test_hit_all_keeps_the_limit_when_the_breaker_closes_in_the_middle_of_a_window(env, monkeypatch):
    """D7 / T-D7-2: the same scenario through `hit_all`, the path /api/search uses."""
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.4)
    tag = uuid.uuid4().hex[:8]
    minute = SlidingWindowLimiter(5, 30, name=f"d7m-{tag}", gate=redis_gate)
    day = SlidingWindowLimiter(1000, 3000, name=f"d7d-{tag}", gate=redis_gate)
    try:
        redis_gate.trip()
        allowed = sum(hit_all([minute, day], "u") is None for _ in range(3))
        assert allowed == 3
        time.sleep(0.5)
        allowed += sum(hit_all([minute, day], "u") is None for _ in range(10))
        assert allowed == 5, f"limit 5 let {allowed} through"
        assert hit_all([minute, day], "u")[0] == 0  # the minute limiter refused
    finally:
        minute.reset()
        day.reset()


def test_search_route_never_exceeds_the_limit_when_the_breaker_closes_mid_burst(env, monkeypatch):
    monkeypatch.setattr(settings, "redis_cooldown_seconds", 0.4)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    search_route.per_minute_limiter.limit = 4
    search_route.per_minute_limiter.reset()
    try:
        redis_gate.trip()  # a slow cache lookup opened the breaker
        codes = [env.client.post("/api/search", headers=me, json={"query": f"a b {i}"}).status_code
                 for i in range(3)]
        time.sleep(0.5)  # breaker closed: Redis answers again
        codes += [env.client.post("/api/search", headers=me, json={"query": f"a c {i}"}).status_code
                  for i in range(8)]
        assert codes.count(200) == 4 and codes.count(429) == 7, codes
    finally:
        search_route.per_minute_limiter.limit = 0
        search_route.per_minute_limiter.reset()


def test_in_memory_mirror_is_bounded_and_forgets_expired_keys():
    clock = [0.0]
    lim = SlidingWindowLimiter(2, 10, clock=lambda: clock[0], name=None)
    for i in range(30000):
        clock[0] = i * 0.001
        lim.hit(f"k{i}")
    assert len(lim._hits) <= 20000
    clock[0] = 1000.0
    for i in range(10000):
        lim.hit(f"later{i}")
    assert not any(k.startswith("k") for k in lim._hits)  # the expired keys were dropped
    assert len(lim._hits) <= 20000
