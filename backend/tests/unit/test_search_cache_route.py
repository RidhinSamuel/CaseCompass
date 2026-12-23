"""CC-061 through the HTTP route: hit, semantic hit, invalidation, never-cache rules, outage.

The pipeline (embedding, retrieval, LLM) is replaced by a counting fake, the database by a fake
that says whether any document is unfinished. Redis is an in-memory fake.
"""
import uuid
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import search as search_route
from app.core.config import settings
from app.core.redis_client import redis_gate
from app.db.session import get_db
from app.services.rag import LLMUnavailableError
from tests.redis_support import DeadRedis, axis, fake_client, make_hit, unit_vec

pytestmark = pytest.mark.unit

# `docs_version` is the user's `users.docs_version` (Postgres); a test that "uploads or deletes a
# document" increments it, as the real routes and the ingest worker do in their transaction.
USER_A = SimpleNamespace(id=uuid.uuid4(), docs_version=0)
USER_B = SimpleNamespace(id=uuid.uuid4(), docs_version=0)
BODY = {"query": "What rate of compensation applies?", "case_id": "CASE-1", "top_k": 5}


class Pipeline:
    """Counts how often the expensive parts run; the answer can be changed per test."""

    def __init__(self):
        self.llm_calls = 0
        self.embeds = 0
        self.answer = "Nine percent [1]."
        self.hits = 1
        self.error = None
        self.vec = axis()
        self.unfinished = False
        self.last_vec_arg = "unset"

    def answer_question(self, _db, *, user_id, query, case_id=None, top_k=5, query_vec=None):
        self.last_vec_arg = query_vec
        if self.error:
            raise self.error
        self.llm_calls += 1
        hits = [make_hit() for _ in range(self.hits)]
        return search_route.SearchResponse(query=query, answer=self.answer, hits=hits)

    def embed_query(self, _text):
        self.embeds += 1
        return list(self.vec)


@pytest.fixture()
def api(app, client, monkeypatch):
    pipe = Pipeline()
    state = SimpleNamespace(user=USER_A)
    USER_A.docs_version = USER_B.docs_version = 0
    monkeypatch.setattr(search_route, "answer_question", pipe.answer_question)
    monkeypatch.setattr(search_route, "embed_query", pipe.embed_query)
    monkeypatch.setattr(
        search_route, "_has_unfinished_documents", lambda *_a, **_k: pipe.unfinished
    )
    app.dependency_overrides[get_current_user] = lambda: state.user
    app.dependency_overrides[get_db] = lambda: None
    redis_gate.use_client(fake_client())
    search_route.per_minute_limiter.reset()
    search_route.per_day_limiter.reset()
    monkeypatch.setattr(settings, "search_rate_limit_per_minute", 0)
    search_route.per_minute_limiter.limit = 0
    search_route.per_day_limiter.limit = 0
    yield SimpleNamespace(client=client, pipe=pipe, state=state, mp=monkeypatch)
    app.dependency_overrides.clear()


def _post(api, body=None):
    return api.client.post("/api/search", json=body or BODY)


def _semantic_on(api, threshold=0.95):
    """The shipped default is 1.0 (off, T-B1-1); tests of the semantic path switch it on."""
    api.mp.setattr(settings, "query_cache_semantic_threshold", threshold)


def test_by_default_semantic_matching_is_off_and_nothing_is_embedded(api):
    assert settings.query_cache_semantic_threshold == 1.0
    _post(api)
    r = _post(api, {**BODY, "query": "What is the rate of compensation that applies?"})
    assert r.headers["X-Cache"] == "miss"  # a reworded question is never reused by default
    assert api.pipe.embeds == 0 and api.pipe.llm_calls == 2


def test_second_identical_search_is_a_hit_and_skips_the_pipeline(api):
    _semantic_on(api)
    first = _post(api)
    second = _post(api)
    assert first.status_code == second.status_code == 200
    assert first.headers["X-Cache"] == "miss" and first.json()["cache"] == "miss"
    assert second.headers["X-Cache"] == "hit" and second.json()["cache"] == "hit"
    assert api.pipe.llm_calls == 1
    assert api.pipe.embeds == 1  # only the first search embedded (for the semantic lookup)
    a, b = first.json(), second.json()
    assert (a["answer"], a["hits"]) == (b["answer"], b["hits"])


def test_a_hit_is_shown_under_the_question_as_asked(api):
    _post(api)
    r = _post(api, {**BODY, "query": "  WHAT RATE OF COMPENSATION APPLIES?  "})
    assert r.json()["cache"] == "hit"
    assert r.json()["query"] == "  WHAT RATE OF COMPENSATION APPLIES?  "


def test_a_hit_does_not_use_the_llm_limiter_but_does_use_the_user_limit(api):
    from app.services.rag import llm_limiter

    api.mp.setattr(llm_limiter, "limit", 1)
    llm_limiter.reset()
    search_route.per_minute_limiter.limit = 3
    for _ in range(3):
        assert _post(api).status_code == 200
    assert _post(api).status_code == 429  # hits count against the per-user search limit
    search_route.per_minute_limiter.limit = 0


def test_other_settings_other_case_or_other_user_do_not_hit(api):
    _post(api)
    assert _post(api, {**BODY, "top_k": 6}).headers["X-Cache"] == "miss"
    assert _post(api, {**BODY, "case_id": "CASE-2"}).headers["X-Cache"] == "miss"
    assert _post(api, {**BODY, "case_id": None}).headers["X-Cache"] == "miss"
    api.state.user = USER_B
    assert _post(api).headers["X-Cache"] == "miss"
    assert api.pipe.llm_calls == 5


def test_upload_delete_or_ingest_invalidates(api):
    _post(api)
    assert _post(api).headers["X-Cache"] == "hit"
    USER_A.docs_version += 1  # a document was uploaded, deleted or ingested (Postgres)
    assert _post(api).headers["X-Cache"] == "miss"
    assert _post(api).headers["X-Cache"] == "hit"


def test_one_users_new_version_leaves_another_users_entries(api):
    api.state.user = USER_B
    _post(api)
    api.state.user = USER_A
    _post(api)
    USER_A.docs_version += 1
    api.state.user = USER_B
    assert _post(api).headers["X-Cache"] == "hit"


# ---- semantic ------------------------------------------------------------------------------


def test_rephrased_question_is_a_semantic_hit_and_embeds_once(api):
    _semantic_on(api)
    api.pipe.vec = axis()
    _post(api)
    api.pipe.vec = unit_vec(0.97)
    asked = "what rate of the compensation applies"  # only case, punctuation and an article differ
    r = _post(api, {**BODY, "query": asked})
    assert r.headers["X-Cache"] == "semantic-hit"
    assert r.json()["answer"] == "Nine percent [1]."
    assert r.json()["query"] == asked
    assert api.pipe.llm_calls == 1


def test_a_similar_embedding_is_not_enough_the_wording_guard_must_agree(api):
    """T-B1-1: a different word in the same place is a different question, whatever the cosine."""
    _semantic_on(api)
    api.pipe.vec = axis()
    _post(api, {**BODY, "query": "Was the force majeure defence accepted?"})
    api.pipe.vec = unit_vec(0.957)  # the cosine the tester measured for accepted / rejected
    r = _post(api, {**BODY, "query": "Was the force majeure defence rejected?"})
    assert r.headers["X-Cache"] == "miss"
    assert api.pipe.llm_calls == 2


def test_a_question_below_the_threshold_is_a_miss_and_reuses_its_embedding(api):
    _semantic_on(api)
    _post(api)
    api.pipe.vec = unit_vec(0.949)
    r = _post(api, {**BODY, "query": "Something else entirely"})
    assert r.headers["X-Cache"] == "miss"
    assert api.pipe.last_vec_arg == unit_vec(0.949)  # the embedding was passed on, not redone
    assert api.pipe.llm_calls == 2


def test_semantic_matching_off_means_no_embedding_in_the_route(api):
    api.mp.setattr(settings, "query_cache_semantic_threshold", 1.0)
    _post(api)
    _post(api, {**BODY, "query": "different words"})
    assert api.pipe.embeds == 0 and api.pipe.last_vec_arg is None


def test_semantic_hit_never_crosses_users(api):
    _semantic_on(api)
    _post(api)
    api.state.user = USER_B
    api.pipe.vec = axis()
    assert _post(api, {**BODY, "query": "reworded"}).headers["X-Cache"] == "miss"


# ---- never cache ---------------------------------------------------------------------------


def test_llm_error_is_not_cached(api):
    api.pipe.error = LLMUnavailableError("busy", retry_after=5)
    assert _post(api).status_code == 503
    api.pipe.error = None
    r = _post(api)
    assert r.status_code == 200 and r.headers["X-Cache"] == "miss"
    assert api.pipe.llm_calls == 1


def test_unexpected_pipeline_error_is_not_cached(api):
    api.pipe.error = RuntimeError("boom")
    with pytest.raises(RuntimeError):
        _post(api)
    api.pipe.error = None
    assert _post(api).headers["X-Cache"] == "miss"


@pytest.mark.parametrize(
    ("answer", "hits"),
    [("I could not find that in your documents.", 0), ("I could not find that in your documents.", 2)],
)
def test_not_found_and_empty_retrieval_are_not_cached(api, answer, hits):
    api.pipe.answer, api.pipe.hits = answer, hits
    _post(api)
    assert _post(api).headers["X-Cache"] == "miss"
    assert api.pipe.llm_calls == 2


def test_nothing_is_cached_while_documents_are_pending_or_processing(api):
    api.pipe.unfinished = True
    _post(api)
    assert _post(api).headers["X-Cache"] == "miss"
    api.pipe.unfinished = False  # ingestion finished
    assert _post(api).headers["X-Cache"] == "miss"  # computed now, stored now
    assert _post(api).headers["X-Cache"] == "hit"
    assert api.pipe.llm_calls == 3


def test_the_unfinished_check_is_scoped_to_the_case_of_the_search():
    """With a case id only that case's documents matter; without one, any of the user's."""
    from sqlalchemy.dialects import postgresql

    captured = []

    class Db:
        def execute(self, stmt):
            captured.append(str(stmt.compile(dialect=postgresql.dialect())))
            return SimpleNamespace(scalar=lambda: False)

    search_route._has_unfinished_documents(Db(), uuid.uuid4(), "CASE-1")
    search_route._has_unfinished_documents(Db(), uuid.uuid4(), None)
    assert "documents.case_id" in captured[0] and "documents.case_id" not in captured[1]
    assert all("documents.status IN" in c for c in captured)


def test_a_failing_unfinished_check_means_do_not_cache():
    class Db:
        def execute(self, _stmt):
            raise RuntimeError("db hiccup")

    assert search_route._has_unfinished_documents(Db(), uuid.uuid4(), None) is True


def test_poisoned_cache_value_is_a_miss_and_the_search_still_works(api):
    api.mp.setattr(settings, "query_cache_semantic_threshold", 1.0)
    _post(api)
    redis = redis_gate._client
    (key,) = [k for k in redis.keys("*:qc:*")]
    redis.set(key, "{broken")
    r = _post(api)
    assert r.status_code == 200 and r.headers["X-Cache"] == "miss"


# ---- Redis problems never reach the user ---------------------------------------------------


def test_redis_down_from_the_start_search_works_as_before(api):
    redis_gate.use_client(DeadRedis())
    r1, r2 = _post(api), _post(api)
    assert r1.status_code == r2.status_code == 200
    assert r1.headers["X-Cache"] == r2.headers["X-Cache"] == "bypass"
    assert api.pipe.llm_calls == 2


def test_redis_killed_mid_run_search_keeps_working(api):
    assert _post(api).headers["X-Cache"] == "miss"
    assert _post(api).headers["X-Cache"] == "hit"
    redis_gate.use_client(DeadRedis())  # Redis killed
    after = _post(api)
    assert after.status_code == 200 and after.headers["X-Cache"] == "bypass"
    assert after.json()["answer"] == "Nine percent [1]."


def test_without_redis_url_the_cache_is_bypassed(api):
    redis_gate.reset()  # no client, REDIS_URL empty
    r = _post(api)
    assert r.status_code == 200 and r.headers["X-Cache"] == "bypass" and r.json()["cache"] == "bypass"


def test_switched_off_cache_is_bypassed_even_with_redis(api):
    api.mp.setattr(settings, "query_cache_enabled", False)
    assert _post(api).headers["X-Cache"] == "bypass"
    assert _post(api).headers["X-Cache"] == "bypass"
    assert api.pipe.llm_calls == 2


def test_redis_dying_between_lookup_and_store_still_returns_the_answer(api):
    original = api.pipe.answer_question

    def answer_then_kill(*a, **k):
        result = original(*a, **k)
        redis_gate.use_client(DeadRedis())
        return result

    api.mp.setattr(search_route, "answer_question", answer_then_kill)
    r = _post(api)
    assert r.status_code == 200 and r.json()["answer"] == "Nine percent [1]."


# ---- counters and the metrics endpoint -----------------------------------------------------


def test_counts_and_the_cache_endpoint(api):
    _post(api)
    _post(api)
    _post(api)
    r = api.client.get("/api/system/cache")
    assert r.status_code == 200
    body = r.json()
    assert (body["hits"], body["misses"], body["stored"]) == (2, 1, 1)
    assert body["hit_ratio"] == pytest.approx(2 / 3, abs=1e-3)
    assert body["redis"] == "up" and body["scope"] == "all processes"
    assert "user" not in str(body).lower() and BODY["query"] not in str(body)


def test_the_cache_endpoint_shows_only_the_callers_own_counters(api):
    """T-B1-9: another user's traffic is never visible."""
    _post(api)
    _post(api)  # user A: 1 miss, 1 hit
    api.state.user = USER_B
    assert api.client.get("/api/system/cache").json()["hits"] == 0
    assert api.client.get("/api/system/cache").json()["misses"] == 0
    _post(api)  # user B: 1 miss (own entry, not A's)
    body = api.client.get("/api/system/cache").json()
    assert (body["hits"], body["misses"]) == (0, 1)
    api.state.user = USER_A
    body = api.client.get("/api/system/cache").json()
    assert (body["hits"], body["misses"]) == (1, 1)


def test_cache_endpoint_needs_a_login(app, client):
    app.dependency_overrides.clear()
    assert client.get("/api/system/cache").status_code == 401


def test_cache_endpoint_with_redis_down_reports_this_process(api):
    _post(api)
    redis_gate.use_client(DeadRedis())
    body = api.client.get("/api/system/cache").json()
    assert body["redis"] == "down" and body["scope"] == "this process"
