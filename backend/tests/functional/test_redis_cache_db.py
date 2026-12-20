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
from sqlalchemy import delete

from app.api.routes import auth as auth_route
from app.api.routes import documents as documents_route
from app.api.routes import search as search_route
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter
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
REPHRASED = BASE_QUESTION.replace("what rate", "what exact rate")  # one word more: cosine ~0.96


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
        return "ANSWER " + (match.group(1) if match else "none")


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


def test_rephrased_question_is_a_semantic_hit(env):
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    r = env.search(me, REPHRASED)
    assert r.headers["X-Cache"] == "semantic-hit" and env.llm.calls == 1
    unrelated = env.search(me, "who is liable for the damaged roof of the leased warehouse")
    assert unrelated.headers["X-Cache"] == "miss"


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


def test_cache_endpoint_counts_what_happened(env):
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
        assert env.client.get("/ready").json() == {"status": "ready", "redis": "down"}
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
