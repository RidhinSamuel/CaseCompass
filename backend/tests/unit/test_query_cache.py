"""CC-061: the query cache service (fake Redis, no Postgres, no model)."""
import json
import time
import uuid

import pytest

from app.core.config import settings
from app.services import cache as cache_mod
from app.services.cache import (
    QueryCache,
    cacheable,
    cosine,
    normalise_question,
    settings_fingerprint,
)
from tests.redis_support import DeadRedis, axis, fake_client, gate_with, make_response, unit_vec

pytestmark = pytest.mark.unit

USER_A, USER_B = str(uuid.uuid4()), str(uuid.uuid4())
QUESTION = "What rate of compensation applies to delay in possession?"


@pytest.fixture(autouse=True)
def _semantic_matching_on(monkeypatch):
    """The shipped default is 1.0 (semantic matching OFF, T-B1-1). The tests of the semantic
    lookup below need it on, so this module switches it on explicitly, at the old 0.95."""
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 0.95)


@pytest.fixture()
def rc():
    return fake_client()


@pytest.fixture()
def cache(rc):
    return QueryCache(gate_with(rc))


def _ctx(cache, user=USER_A, case="CASE-1", query=QUESTION, top_k=5, version=1):
    ctx = cache.begin(user, case, query, top_k, version)
    assert ctx is not None
    return ctx


# ---- keys and normalisation ----------------------------------------------------------------


def test_normalisation_ignores_case_width_and_spacing_only():
    base = normalise_question("What  is the RATE?")
    assert base == normalise_question("  what is the rate? ")
    assert base == normalise_question("ｗｈａｔ is the rate?")  # full-width letters (NFKC)
    assert base != normalise_question("what is the rate")  # punctuation is part of the question


def test_keys_hold_no_question_text_no_case_id_and_the_environment(cache, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "test")
    ctx = _ctx(cache, case="SECRET-CASE-NUMBER", query="very private question about Mr X")
    for key in (ctx.exact_key, ctx.semantic_key):
        assert key.startswith("cc:test:")
        assert "private" not in key and "Mr X" not in key and "SECRET-CASE" not in key
    assert USER_A in ctx.exact_key
    assert len(ctx.exact_key) < 200


def test_no_case_uses_a_distinct_case_slot(cache):
    assert _ctx(cache, case=None).exact_key != _ctx(cache, case="-").exact_key


def test_different_question_case_top_k_user_give_different_keys(cache):
    base = _ctx(cache)
    assert base.exact_key == _ctx(cache, query=QUESTION.upper()).exact_key
    assert base.exact_key != _ctx(cache, query="another question").exact_key
    assert base.exact_key != _ctx(cache, case="CASE-2").exact_key
    assert base.exact_key != _ctx(cache, top_k=6).exact_key
    assert base.exact_key != _ctx(cache, user=USER_B).exact_key
    assert base.exact_key != _ctx(cache, version=2).exact_key


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("rerank_enabled", False),
        ("rerank_model", "other/model"),
        ("retrieval_candidates", 7),
        ("rrf_k", 61),
        ("bm25_k1", 1.3),
        ("hf_embedding_model", "other/embedder"),
        ("gemini_model", "other-llm"),
    ],
)
def test_changing_a_pipeline_setting_changes_the_fingerprint(monkeypatch, name, value):
    before = settings_fingerprint(5)
    monkeypatch.setattr(settings, name, value)
    assert settings_fingerprint(5) != before


def test_cache_is_off_without_redis_or_when_switched_off(rc, monkeypatch):
    off = QueryCache(gate_with(None))  # nothing injected, REDIS_URL empty
    assert off.enabled is False and off.begin(USER_A, None, "q", 5, 1) is None
    on = QueryCache(gate_with(rc))
    monkeypatch.setattr(settings, "query_cache_enabled", False)
    assert on.enabled is False and on.begin(USER_A, None, "q", 5, 1) is None


# ---- exact entries -------------------------------------------------------------------------


def test_round_trip_returns_answer_and_sources(cache, rc):
    ctx = _ctx(cache)
    assert cache.get_exact(ctx) is None
    resp = make_response(QUESTION, "Nine percent [1].", hits=2)
    assert cache.store(ctx, resp, None) is True
    got = cache.get_exact(ctx)
    assert got.answer == "Nine percent [1]."
    assert [h.model_dump() for h in got.hits] == [h.model_dump() for h in resp.hits]
    assert 0 < rc.ttl(ctx.exact_key) <= settings.query_cache_ttl_seconds


def test_ttl_comes_from_the_setting(cache, rc, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_ttl_seconds", 120)
    ctx = _ctx(cache)
    cache.store(ctx, make_response(), None)
    assert 100 < rc.ttl(ctx.exact_key) <= 120


def test_entry_disappears_when_the_ttl_ends(cache, rc):
    ctx = _ctx(cache)
    cache.store(ctx, make_response(), None)
    rc.expire(ctx.exact_key, 1)
    rc.pexpire(ctx.exact_key, 1)
    import time

    time.sleep(0.05)
    assert cache.get_exact(ctx) is None


def test_stored_value_has_only_the_answer_the_sources_and_the_checks(cache, rc):
    ctx = _ctx(cache)
    cache.store(ctx, make_response(QUESTION), None)
    stored = json.loads(rc.get(ctx.exact_key))
    assert set(stored) == {"v", "user_id", "case", "answer", "hits"}
    assert QUESTION not in rc.get(ctx.exact_key)  # an exact entry stores no question text
    assert stored["user_id"] == USER_A


def test_oversized_answer_is_not_stored(cache, rc, monkeypatch):
    monkeypatch.setattr(cache_mod, "_MAX_VALUE_BYTES", 500)
    ctx = _ctx(cache)
    assert cache.store(ctx, make_response(answer="x" * 1000), None) is False
    assert rc.get(ctx.exact_key) is None


# ---- invalidation (the version comes from Postgres, T-B1-2) --------------------------------


def test_a_new_documents_version_makes_every_earlier_entry_unreachable(cache):
    old = _ctx(cache, version=4)
    cache.store(old, make_response(), axis())
    new = _ctx(cache, version=5)  # a document was uploaded, deleted or ingested
    assert new.version != old.version and new.exact_key != old.exact_key
    assert new.semantic_key != old.semantic_key
    assert cache.get_exact(new) is None
    assert cache.get_semantic(new, axis()) is None
    assert cache.get_exact(old) is not None  # (a search that still holds the old version)


def test_a_new_version_for_one_user_leaves_other_users_alone(cache):
    b = _ctx(cache, user=USER_B, version=1)
    cache.store(b, make_response(), None)
    assert _ctx(cache, user=USER_A, version=2).exact_key != _ctx(cache, user=USER_A).exact_key
    assert cache.get_exact(_ctx(cache, user=USER_B, version=1)) is not None


def test_the_version_is_stable_between_searches_without_a_change(cache):
    assert _ctx(cache).exact_key == _ctx(cache).exact_key


def test_redis_holds_no_version_state_so_flushing_or_filling_it_cannot_revive_an_answer(cache, rc):
    old = _ctx(cache, version=1)
    cache.store(old, make_response(), axis())
    assert not [k for k in rc.scan_iter("*") if ":qcv:" in k]  # no version key exists
    rc.flushall()  # Redis lost everything
    fresh = _ctx(cache, version=2)
    assert cache.get_exact(fresh) is None
    cache.store(fresh, make_response(answer="new"), None)
    assert not [k for k in rc.scan_iter("*") if ":qcv:" in k]
    assert cache.get_exact(_ctx(cache, version=1)) is None  # the old key is gone, not revived


def test_begin_makes_no_redis_call(rc):
    dead = DeadRedis()
    cache = QueryCache(gate_with(dead))
    assert cache.begin(USER_A, None, "q", 5, 3) is not None
    assert dead.calls == 0


# ---- isolation between users ---------------------------------------------------------------


def test_another_user_never_gets_the_entry(cache):
    cache.store(_ctx(cache, user=USER_A), make_response(), axis())
    ctx_b = _ctx(cache, user=USER_B)
    assert cache.get_exact(ctx_b) is None
    assert cache.get_semantic(ctx_b, axis()) is None


def test_a_value_planted_under_another_users_key_is_rejected(cache, rc):
    """Even if a key collided or was copied, the user id inside the value must match."""
    a = _ctx(cache, user=USER_A)
    cache.store(a, make_response(), axis())
    b = _ctx(cache, user=USER_B)
    rc.set(b.exact_key, rc.get(a.exact_key))
    rc.lpush(b.semantic_key, rc.lrange(a.semantic_key, 0, -1)[0])
    assert cache.get_exact(b) is None
    assert cache.get_semantic(b, axis()) is None


def test_a_value_for_another_case_is_rejected(cache, rc):
    one, two = _ctx(cache, case="C1"), _ctx(cache, case="C2")
    cache.store(one, make_response(), axis())
    rc.set(two.exact_key, rc.get(one.exact_key))
    rc.lpush(two.semantic_key, rc.lrange(one.semantic_key, 0, -1)[0])
    assert cache.get_exact(two) is None and cache.get_semantic(two, axis()) is None


# ---- semantic lookup -----------------------------------------------------------------------


def test_cosine_basics():
    import numpy as np

    assert cosine(np.array([1, 0], dtype="f4"), np.array([1, 0], dtype="f4")) == pytest.approx(1)
    assert cosine(np.array([1, 0], dtype="f4"), np.array([0, 1], dtype="f4")) == pytest.approx(0)
    assert cosine(np.zeros(2, dtype="f4"), np.array([1, 0], dtype="f4")) == -1.0


@pytest.fixture()
def seeded(cache):
    ctx = _ctx(cache)
    cache.store(ctx, make_response(answer="Stored answer."), axis())
    return ctx


def test_threshold_boundary_0_949_misses_and_0_9501_hits(cache, seeded):
    assert settings.query_cache_semantic_threshold == 0.95  # set by this module's fixture
    assert cache.get_semantic(seeded, unit_vec(0.949)) is None
    assert cache.get_semantic(seeded, unit_vec(0.9499)) is None
    assert cache.get_semantic(seeded, unit_vec(0.9501)).answer == "Stored answer."
    assert cache.get_semantic(seeded, unit_vec(0.99)).answer == "Stored answer."


def test_a_similarity_exactly_at_the_threshold_counts(cache, seeded, monkeypatch):
    import numpy as np

    probe = unit_vec(0.95)
    exact = cosine(np.asarray(probe, dtype="f4"), np.asarray(axis(), dtype="f4"))
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", exact)
    assert cache.get_semantic(seeded, probe) is not None
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", exact + 1e-6)
    assert cache.get_semantic(seeded, probe) is None


def test_threshold_1_turns_semantic_matching_off(cache, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_semantic_threshold", 1.0)
    assert cache.semantic_enabled is False
    ctx = _ctx(cache)
    cache.store(ctx, make_response(), axis())
    assert cache.get_semantic(ctx, axis()) is None


def test_zero_max_entries_turns_semantic_matching_off(cache, rc, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_max_entries_per_user", 0)
    ctx = _ctx(cache)
    cache.store(ctx, make_response(), axis())
    assert rc.llen(ctx.semantic_key) == 0 and cache.get_semantic(ctx, axis()) is None
    assert cache.get_exact(ctx) is not None  # exact matching still works


def test_semantic_best_match_wins(cache):
    ctx = _ctx(cache)
    cache.store(ctx, make_response(answer="Far."), unit_vec(0.96))
    cache.store(ctx, make_response(answer="Near."), unit_vec(0.999))
    cache.store(ctx, make_response(answer="Other."), [0.0, 0.0, 1.0] + [0.0] * 381)
    assert cache.get_semantic(ctx, axis()).answer == "Near."


def test_semantic_list_is_bounded_and_keeps_the_newest(cache, rc, monkeypatch):
    monkeypatch.setattr(settings, "query_cache_max_entries_per_user", 3)
    ctx = _ctx(cache)
    for i in range(6):
        v = [0.0] * settings.embedding_dim
        v[i + 2] = 1.0  # mutually orthogonal questions
        cache.store(ctx, make_response(answer=f"answer {i}"), v)
    assert rc.llen(ctx.semantic_key) == 3
    newest = [0.0] * settings.embedding_dim
    newest[7] = 1.0
    oldest = [0.0] * settings.embedding_dim
    oldest[2] = 1.0
    assert cache.get_semantic(ctx, newest).answer == "answer 5"
    assert cache.get_semantic(ctx, oldest) is None  # pushed out by the bound
    assert 0 < rc.ttl(ctx.semantic_key) <= settings.query_cache_ttl_seconds


def test_semantic_ignores_other_settings_case_and_version(cache):
    ctx = _ctx(cache)
    cache.store(ctx, make_response(), axis())
    assert cache.get_semantic(_ctx(cache, top_k=7), axis()) is None  # other settings
    assert cache.get_semantic(_ctx(cache, case="CASE-9"), axis()) is None  # other case
    assert cache.get_semantic(_ctx(cache, version=2), axis()) is None  # other documents version


def test_entry_for_another_embedding_size_is_ignored(cache):
    ctx = _ctx(cache)
    cache.store(ctx, make_response(), [1.0, 0.0, 0.0])
    assert cache.get_semantic(ctx, axis()) is None


# ---- poisoned values -----------------------------------------------------------------------

_GOOD = {"v": 1, "answer": "x", "hits": []}


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "",
        "[]",
        "null",
        "42",
        '"a string"',
        '{"v": 1}',
        json.dumps({**_GOOD, "user_id": "someone-else", "case": "-"}),
        json.dumps({**_GOOD, "v": 2, "user_id": "@u", "case": "@c"}),
        json.dumps({**_GOOD, "user_id": "@u", "case": "wrong-case"}),
        json.dumps({**_GOOD, "user_id": "@u", "case": "@c", "answer": 123}),
        json.dumps({**_GOOD, "user_id": "@u", "case": "@c", "hits": "nope"}),
        json.dumps({**_GOOD, "user_id": "@u", "case": "@c", "hits": [{"chunk_id": "x"}]}),
        json.dumps({**_GOOD, "user_id": "@u", "case": "@c", "hits": [{"score": "NaN"}]}),
        "\x00\xff",
    ],
)
def test_poisoned_exact_values_are_a_miss(cache, rc, raw):
    ctx = _ctx(cache)
    raw = raw.replace("@u", ctx.user_id).replace("@c", ctx.case)
    rc.set(ctx.exact_key, raw)
    assert cache.get_exact(ctx) is None
    cache.flush(ctx)
    assert cache.stats(USER_A)["bad_values"] >= 1


def test_wrong_redis_type_at_the_key_is_a_miss_not_an_error_and_heals(cache, rc):
    ctx = _ctx(cache)
    rc.rpush(ctx.exact_key, "a list, not a string")
    assert cache.get_exact(ctx) is None
    assert rc.exists(ctx.exact_key) == 0  # the wrongly typed key was dropped
    rc.set(ctx.semantic_key, "a string, not a list")
    assert cache.get_semantic(ctx, axis()) is None
    assert rc.exists(ctx.semantic_key) == 0
    assert cache._gate.cooling_down is False  # a data problem does not open the breaker (T-B1-4)


def _semantic_entry(ctx, **over):
    entry = {
        **_GOOD, "user_id": ctx.user_id, "case": ctx.case, "fp": ctx.fingerprint,
        "q": ctx.question, "at": time.time(), "emb": cache_mod._pack(axis()),
    }
    entry.update(over)
    return json.dumps(entry)


@pytest.mark.parametrize(
    "over",
    [
        {"emb": "!!!not base64!!!"},
        {"emb": ""},
        {"emb": cache_mod._pack([1.0, 0.0])},  # wrong dimension
        {"emb": cache_mod._pack([float("nan")] + [0.0] * 383)},
        {"emb": cache_mod._pack([float("inf")] + [0.0] * 383)},
        {"emb": 12345},
        {"hits": [{"nope": 1}]},
        {"user_id": "someone-else"},
        {"fp": "other-settings"},
        {"at": "yesterday"},
        {"at": time.time() + 3600},  # written "in the future"
        {"q": 42},
    ],
)
def test_poisoned_semantic_entries_are_skipped(cache, rc, over):
    ctx = _ctx(cache)
    rc.lpush(ctx.semantic_key, _semantic_entry(ctx, **over))
    rc.lpush(ctx.semantic_key, "garbage")
    assert cache.get_semantic(ctx, axis()) is None
    rc.lpush(ctx.semantic_key, _semantic_entry(ctx))  # a good one still works beside bad ones
    assert cache.get_semantic(ctx, axis()).answer == "x"


# ---- Redis down ----------------------------------------------------------------------------


def test_every_operation_survives_a_dead_redis(rc):
    live = QueryCache(gate_with(rc))
    ctx = _ctx(live)
    dead = QueryCache(gate_with(DeadRedis()))
    assert dead.begin(USER_A, "C", "q", 5, 1) is not None  # no Redis call yet
    assert dead.get_exact(ctx) is None
    assert dead.begin(USER_A, "C", "q", 5, 1) is None  # the breaker is open now: bypass
    assert dead.get_semantic(ctx, axis()) is None
    assert dead.store(ctx, make_response(), axis()) is False
    dead.record_events(USER_A, ["hit"])  # no exception
    stats = dead.stats(USER_A)
    assert stats["redis"] == "down" and stats["scope"] == "this process"
    assert stats["this_process"] == {"hit": 1}


def test_redis_dying_between_lookup_and_store_is_harmless(rc):
    cache = QueryCache(gate_with(rc))
    ctx = _ctx(cache)
    cache._gate.use_client(DeadRedis())
    assert cache.store(ctx, make_response(), axis()) is False


def test_unexpected_error_while_building_keys_is_a_skip(cache, monkeypatch):
    def boom(_top_k):
        raise RuntimeError("bug")

    monkeypatch.setattr(cache_mod, "settings_fingerprint", boom)
    assert cache.begin(USER_A, None, "q", 5, 1) is None


# ---- never cache ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("answer", "hits", "expected"),
    [
        ("Nine percent [1].", 1, True),
        ("Nine percent [1].", 0, False),  # empty retrieval
        ("I could not find that in your documents.", 0, False),
        ("I could not find that in your documents.", 2, False),  # the LLM said it found nothing
        ("i COULD not find THAT in your documents - sorry", 2, False),
        ("   ", 2, False),
        ("", 2, False),
    ],
)
def test_cacheable_rules(answer, hits, expected):
    assert cacheable(make_response(answer=answer, hits=hits)) is expected


# ---- counters ------------------------------------------------------------------------------


def test_counters_are_shared_through_redis_and_give_a_ratio(cache, rc):
    other_process = QueryCache(gate_with(rc))
    cache.record_events(USER_A, ["hit", "hit", "semantic-hit", "miss", "store"])
    other_process.record_events(USER_A, ["miss"])
    stats = cache.stats(USER_A)
    assert (stats["hits"], stats["semantic_hits"], stats["misses"], stats["stored"]) == (2, 1, 2, 1)
    assert stats["hit_ratio"] == pytest.approx(0.6)  # (2 + 1) / (2 + 1 + 2)
    assert stats["scope"] == "all processes" and stats["redis"] == "up"
    assert set(stats) >= {"enabled", "ttl_seconds", "semantic_threshold", "bad_values"}


def test_stats_with_no_traffic_have_no_ratio(cache):
    assert cache.stats(USER_A)["hit_ratio"] is None
