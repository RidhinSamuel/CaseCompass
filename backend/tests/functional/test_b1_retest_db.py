"""Independent retest of T-B1-2 / -3 / -4 / -5 / -9 against a real Postgres and a real Redis.

Attacks the fix "the documents version lives in Postgres" from angles the developer's tests do
not cover: a search that is already running when a delete or an ingestion commits (the slow
LLM is a fake that blocks on an event, so the interleaving is forced, not hoped for), every
document change while Redis is unreachable and then back with its old entries intact, a
FLUSHALL, two users whose versions are equal, and poisoned values in the real Redis.

Same requirements as `test_redis_cache_db.py` (RUN_FUNCTIONAL_TESTS=1, migrated Postgres,
REDIS_URL); its `env` fixture is reused.
"""
import shutil
import subprocess
import threading
import time
import uuid

import pytest
import redis as redis_lib
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.config import settings
from app.core.redis_client import key_prefix, redis_gate
from app.db.session import SessionLocal
from app.models.user import User
from app.services import rag
from app.workers import ingest_worker as worker
from tests.functional import test_redis_cache_db as base

BASE_QUESTION, POSSESSION, Llm, _free_port = (
    base.BASE_QUESTION, base.POSSESSION, base.Llm, base._free_port
)
env, redis_url = base.env, base.redis_url  # the fixtures of the developer's functional tests

pytestmark = [pytest.mark.functional, base.needs_db]

OTHER = "Interest on late payment accrues at six percent per annum."
NEW_TEXT = ("The tribunal fixed compensation for delay in handing possession of the flat at "
            "twelve percent per annum.")


def _uid(env, headers):
    return uuid.UUID(env.client.get("/api/auth/me", headers=headers).json()["id"])


class BlockingLlm(Llm):
    """The first call waits until `release` is set (a slow LLM); later calls answer at once."""

    def __init__(self):
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()

    def __call__(self, messages):
        first = self.calls == 0
        out = super().__call__(messages)
        if first:
            self.entered.set()
            assert self.release.wait(20), "test did not release the LLM"
        return out


def _search_in_thread(app, headers, query=BASE_QUESTION):
    """Run one search on its own TestClient in a thread (a second, concurrent request)."""
    box = {}

    def run():
        with TestClient(app) as c:
            box["r"] = c.post("/api/search", headers=headers,
                              json={"query": query, "case_id": "CASE-1"})

    t = threading.Thread(target=run)
    t.start()
    return t, box


# ---- T-B1-2: races between a running search and a document change -------------------------


def test_a_search_in_flight_during_a_delete_never_leaves_the_deleted_text_in_the_cache(
    env, app, monkeypatch
):
    """Read version -> retrieve (sees the document) -> slow LLM ... the delete commits ... ->
    store. The stored answer quotes the deleted text but must be filed under the old version."""
    me = env.new_user()
    env.add_document(me, OTHER)
    gone = env.add_document(me, POSSESSION)
    llm = BlockingLlm()
    monkeypatch.setattr(rag, "_generate", llm)
    t, box = _search_in_thread(app, me)
    assert llm.entered.wait(20)
    assert env.client.delete(f"/api/documents/{gone}", headers=me).status_code == 204
    llm.release.set()
    t.join(20)
    assert "nine percent" in str(box["r"].json())  # computed before the delete: fine
    assert box["r"].headers["X-Cache"] == "miss"
    stored = redis_gate.call(lambda c: [c.get(k) for k in c.scan_iter(f"{key_prefix()}qc:*")])
    assert len(stored) == 1 and "nine percent" in stored[0]  # it WAS stored (old version)
    for _ in range(2):
        after = env.search(me)
        assert "nine percent" not in str(after.json()), after.headers["X-Cache"]
    assert after.headers["X-Cache"] == "hit"  # the post-delete answer is cached normally


def test_a_delete_that_commits_between_the_version_read_and_retrieval_is_not_stale(
    env, app, monkeypatch
):
    """The search has read docs_version (authentication) and is embedding its question when
    the delete commits; it retrieves after the commit."""
    me = env.new_user()
    env.add_document(me, OTHER)
    gone = env.add_document(me, POSSESSION)
    entered, release = threading.Event(), threading.Event()
    real_embed = rag.embed_query

    def slow_embed(q):
        if not entered.is_set():
            entered.set()
            assert release.wait(20)
        return real_embed(q)

    monkeypatch.setattr(rag, "embed_query", slow_embed)
    t, box = _search_in_thread(app, me)
    assert entered.wait(20)
    assert env.client.delete(f"/api/documents/{gone}", headers=me).status_code == 204
    release.set()
    t.join(20)
    assert "nine percent" not in str(box["r"].json())
    after = env.search(me)
    assert "nine percent" not in str(after.json())


def test_a_document_ingested_while_a_search_runs_is_found_by_the_next_search(env, app, monkeypatch):
    me = env.new_user()
    env.add_document(me, OTHER)
    llm = BlockingLlm()
    monkeypatch.setattr(rag, "_generate", llm)
    t, box = _search_in_thread(app, me)
    assert llm.entered.wait(20)
    env.add_document(me, NEW_TEXT)  # upload + ingestion commit while the search waits
    llm.release.set()
    t.join(20)
    assert "twelve percent" not in str(box["r"].json())
    after = env.search(me)
    assert "twelve percent" in str(after.json()) and after.headers["X-Cache"] == "miss"


# ---- T-B1-2: every document change while Redis is unreachable ---------------------------------


@pytest.fixture(scope="module")
def noeviction_redis(tmp_path_factory):
    """A second real Redis: 2 MB maxmemory with the default `noeviction` policy."""
    if shutil.which("redis-server") is None:
        pytest.skip("redis-server is not installed")
    port = _free_port()
    proc = subprocess.Popen(
        ["redis-server", "--port", str(port), "--save", "", "--appendonly", "no",
         "--maxmemory", "2mb", "--maxmemory-policy", "noeviction",
         "--dir", str(tmp_path_factory.mktemp("noeviction"))],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    url = f"redis://127.0.0.1:{port}/0"
    for _ in range(50):
        try:
            redis_lib.Redis.from_url(url, socket_connect_timeout=0.2).ping()
            break
        except redis_lib.RedisError:
            time.sleep(0.1)
    yield url
    proc.kill()
    proc.wait()


class Outage:
    """Redis trouble during a document change; afterwards Redis is back with its old keys."""

    def __init__(self, mode, monkeypatch, url, noeviction_url):
        self.mode, self.mp = mode, monkeypatch
        self.url = noeviction_url if mode == "full" else url
        self.mp.setattr(settings, "redis_url", self.url)
        redis_gate.reset()
        if mode == "full":
            redis_lib.Redis.from_url(self.url).flushall()

    def start(self):
        if self.mode == "down":  # a port nothing listens on
            self.mp.setattr(settings, "redis_url", f"redis://127.0.0.1:{_free_port()}/0")
            redis_gate.reset()
        elif self.mode == "breaker":  # breaker open for the whole change
            self.mp.setattr(settings, "redis_cooldown_seconds", 30)
            redis_gate.trip()
        else:  # full: every write refused with OOM, reads still served
            filler = redis_lib.Redis.from_url(self.url)
            with pytest.raises(redis_lib.exceptions.OutOfMemoryError):
                for i in range(100000):
                    filler.set(f"filler:{i}", "x" * 4096)

    def end(self):
        if self.mode != "full":
            self.mp.setattr(settings, "redis_url", self.url)
            self.mp.setattr(settings, "redis_cooldown_seconds", 5)
            redis_gate.reset()


@pytest.mark.parametrize("mode", ["down", "breaker", "full"])
@pytest.mark.parametrize("change", ["delete", "upload", "retry", "ingest"])
def test_a_document_change_during_redis_trouble_is_seen_afterwards(
    env, monkeypatch, redis_url, noeviction_redis, change, mode
):
    outage = Outage(mode, monkeypatch, redis_url, noeviction_redis)
    me = env.new_user()
    env.add_document(me, OTHER)
    target = env.add_document(me, POSSESSION, ingest=change != "ingest")
    if change == "retry":
        with SessionLocal() as db:  # a failed document that still has its chunks
            db.execute(text("UPDATE documents SET status = 'failed' WHERE id = :i"), {"i": target})
            db.commit()
    env.search(me)
    if change != "ingest":
        assert env.search(me).headers["X-Cache"] == "hit"  # an entry sits in the real Redis
    uid = _uid(env, me)
    with SessionLocal() as db:
        v_before = db.scalar(select(User.docs_version).where(User.id == uid))

    outage.start()
    if change == "delete":
        assert env.client.delete(f"/api/documents/{target}", headers=me).status_code == 204
    elif change == "upload":
        env.add_document(me, NEW_TEXT)
    elif change == "retry":
        assert env.client.post(f"/api/documents/{target}/retry", headers=me).status_code == 200
        assert worker.process_document(uuid.UUID(target)) == "ingested"
    else:
        assert worker.process_document(uuid.UUID(target)) == "ingested"
    with SessionLocal() as db:
        assert db.scalar(select(User.docs_version).where(User.id == uid)) > v_before
    outage.end()

    after = env.search(me)
    assert after.headers["X-Cache"] != "hit", (change, mode)
    body = str(after.json())
    if change == "delete":
        assert "nine percent" not in body
    elif change == "upload":
        assert "twelve percent" in body
    else:  # retry and ingest: the re-ingested text is searchable
        assert "nine percent" in body


def test_flushall_loses_nothing_that_matters(env):
    me = env.new_user()
    gone = env.add_document(me, POSSESSION)
    env.add_document(me, OTHER)
    env.search(me)
    assert env.search(me).headers["X-Cache"] == "hit"
    redis_gate.call(lambda c: c.flushall())
    assert env.search(me).headers["X-Cache"] == "miss"  # empty cache: recomputed, not stale
    assert env.client.delete(f"/api/documents/{gone}", headers=me).status_code == 204
    redis_gate.call(lambda c: c.flushall())
    after = env.search(me)
    assert "nine percent" not in str(after.json())
    stats = env.client.get("/api/system/cache", headers=me).json()  # counters gone: no error
    assert stats["redis"] == "up"


def test_two_users_with_the_same_version_and_question_never_share_an_entry(env):
    alice, bob = env.new_user(), env.new_user()
    env.add_document(alice, POSSESSION)
    env.add_document(bob, OTHER)
    ua, ub = _uid(env, alice), _uid(env, bob)
    with SessionLocal() as db:
        va = db.scalar(select(User.docs_version).where(User.id == ua))
        vb = db.scalar(select(User.docs_version).where(User.id == ub))
    assert va == vb  # same version number, same case id, same question
    env.search(alice)
    assert env.search(alice).headers["X-Cache"] == "hit"
    r = env.search(bob)
    assert r.headers["X-Cache"] == "miss" and "nine percent" not in str(r.json())
    # Alice deleting her document does not touch Bob's version
    (doc,) = [d["id"] for d in env.client.get("/api/documents", headers=alice).json()]
    env.client.delete(f"/api/documents/{doc}", headers=alice)
    with SessionLocal() as db:
        assert db.scalar(select(User.docs_version).where(User.id == ub)) == vb
    assert env.search(bob).headers["X-Cache"] == "hit"


# ---- T-B1-3 / -4 / -5 / -9 on the real Redis ---------------------------------------------------


def test_semantic_entries_and_counters_all_have_ttls_and_semantic_entries_expire(
    env, monkeypatch
):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.9)
    monkeypatch.setattr(settings, "query_cache_ttl_seconds", 2)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    keys = redis_gate.call(lambda c: list(c.scan_iter("cc:*")))
    ttl = {k: redis_gate.call(lambda c, k=k: c.ttl(k)) for k in keys}
    assert all(t > 0 for t in ttl.values()), ttl
    counters = [k for k in keys if ":qcm:" in k]
    assert counters and all(25 * 86400 < ttl[k] <= 30 * 86400 for k in counters), ttl
    time.sleep(2.2)
    # a new question keeps the semantic list alive; the old entry must still not be served
    env.search(me, "what is the interest rate on late payment")
    reworded = env.search(me, BASE_QUESTION.replace("what rate", "what is the rate"))
    assert reworded.headers["X-Cache"] == "miss"


@pytest.mark.parametrize("poison", ["bad json", "huge value", "list at exact key",
                                    "hash at semantic key", "wrong user inside"])
def test_poisoned_values_are_a_miss_and_keep_the_breaker_closed(env, monkeypatch, poison):
    if poison == "hash at semantic key":  # otherwise the semantic list would answer
        monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.9)
    me = env.new_user()
    env.add_document(me, POSSESSION)
    env.search(me)
    (exact,) = redis_gate.call(lambda c: list(c.scan_iter(f"{key_prefix()}qc:*")))
    sems = redis_gate.call(lambda c: list(c.scan_iter(f"{key_prefix()}qcs:*")))
    assert len(sems) == (1 if poison == "hash at semantic key" else 0)
    good = redis_gate.call(lambda c: c.get(exact))

    def plant(c):
        if poison == "bad json":
            c.set(exact, "{not json", ex=60)
        elif poison == "huge value":
            c.set(exact, "x" * 1_200_000, ex=60)
        elif poison == "list at exact key":
            c.delete(exact)
            c.rpush(exact, "a")
        elif poison == "hash at semantic key":
            c.delete(sems[0])
            c.hset(sems[0], "a", "b")
            c.delete(exact)  # so the lookup has to read the semantic list
        else:
            c.set(exact, good.replace(str(_uid(env, me)), str(uuid.uuid4())), ex=60)

    redis_gate.call(plant)
    r = env.search(me)
    assert r.status_code == 200 and r.headers["X-Cache"] in ("miss", "hit")
    if poison != "hash at semantic key":
        assert r.headers["X-Cache"] == "miss"
    assert redis_gate.cooling_down is False
    assert env.search(me).headers["X-Cache"] == "hit"  # healed by the next store


def test_cache_endpoint_needs_a_login_and_shows_only_the_caller(env, app):
    alice, bob = env.new_user(), env.new_user()
    env.add_document(alice, POSSESSION)
    env.search(alice)
    env.search(alice)
    with TestClient(app) as anonymous:  # no cookies from the logins above
        assert anonymous.get("/api/system/cache").status_code == 401
        assert anonymous.get("/api/system/cache",
                             headers={"Authorization": "Bearer nonsense"}).status_code == 401
    b = env.client.get("/api/system/cache", headers=bob).json()
    assert (b["hits"], b["misses"], b["stored"], b["this_process"]) == (0, 0, 0, {})
    a = env.client.get("/api/system/cache", headers=alice).json()
    assert (a["hits"], a["misses"]) == (1, 1)
    assert set(a) >= {"hits", "misses"} and "user_id" not in str(a)
