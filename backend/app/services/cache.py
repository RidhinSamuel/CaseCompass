"""Query cache for `POST /api/search`, stored in Redis (CC-061).

What is cached: the final answer, its sources (hits with their text and scores) of one search,
for one user. Nothing else, and never anything for a failed or empty search (see `cacheable`).
Redis only stores cached answers and counters; nothing that decides whether an answer is still
valid lives there.

Keys (all start with `cc:{APP_ENV}:`; no question text, no case id, no secrets, only hashes):

    qc:{user_id}:{case}:{version}:{settings}:{question}   one exact entry (JSON, with a TTL)
    qcs:{user_id}:{version}               bounded list of recent entries for semantic matching
    qcm:{user_id}                         this user's hit / miss counters (hash, with a TTL)

Invalidation without scanning: the user's documents version is part of every key. The version is
`users.docs_version` in Postgres (`app/services/docs_version.py`), bumped in the same transaction
as every upload, delete, retry and finished ingestion, and read from the user row the request
already loaded. A bump therefore cannot be lost to a Redis outage, a breaker cooldown or a full
Redis (T-B1-2); after it every earlier entry of that user is simply never looked up again and ages
out (TTL, or LRU eviction when Redis is full).

Lookup: ONE Redis round trip per search (`fetch`: a pipeline with the exact key and, if semantic
matching is on, the semantic list). Exact entry first (a hash of the normalised question). Only if
`QUERY_CACHE_SEMANTIC_THRESHOLD` is below 1.0 (default 1.0: off, T-B1-1) is the question embedded
with the retrieval embedder and compared with the user's recent entries of the same case, version
and settings: an entry is reused when its cosine similarity reaches the threshold AND the two
questions pass the lexical guard (`app/services/question_guard.py`: same numbers, negations,
names and content words). The list keeps the newest `QUERY_CACHE_MAX_ENTRIES_PER_USER` entries
and is scanned in full (not a vector index). Each entry stores its write time and is ignored once
older than `QUERY_CACHE_TTL_SECONDS` (T-B1-3).

Time budget (T-B1-6): all Redis calls of one search together may take
`QUERY_CACHE_BUDGET_MS`; once spent the rest of the cache work is skipped and the cache (only the
cache, not the rate limiters, T-B1-11) skips itself for `REDIS_COOLDOWN_SECONDS`. The search route
also puts every other Redis call of the request (the two search limits in ONE round trip, the LLM
cap) under the same budget (`redis_time_budget` in `core/redis_client.py`), enforced before each
call from the time spent so far plus the longest reply seen, so a slow Redis cannot make a search
much slower than having no cache.

Safety rules:
- Fail open: any Redis problem, and any problem reading or parsing a value, is a cache miss.
  Nothing in this module raises to the caller. A data problem (wrong key type, bad value) is a miss
  for that call and does not open the circuit breaker (T-B1-4).
- A stored value carries its `user_id` and is checked against the caller's on every read, on top
  of the user id being in the key. A value of the wrong type, bad JSON, wrong shape or wrong
  embedding is ignored.
- A cached answer is only valid for the documents it was computed from, so the route does not
  store one while any of the user's documents (in that case) is still pending or processing.
- Counters are per user; `GET /api/system/cache` shows a user only their own.
"""
import base64
import hashlib
import json
import logging
import math
import time
import unicodedata
from collections import Counter, OrderedDict
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.core.redis_client import (
    RedisGate,
    RedisUnavailableError,
    key_prefix,
    redis_gate,
    request_budget_spent,
)
from app.schemas.document import SearchHit, SearchResponse
from app.services.question_guard import may_share_answer

log = logging.getLogger(__name__)

_VALUE_VERSION = 1
# A user's counters live this long after the last write (T-B1-5: every key has a TTL).
_COUNTER_TTL = 30 * 24 * 3600
_MAX_TRACKED_USERS = 1000  # per-process counters kept for users, least recently used dropped
_CLOCK_SKEW_SECONDS = 60  # a stored write time this far in the future is a bad value
_MAX_VALUE_BYTES = 1_000_000
_NOT_FOUND_MARKER = "could not find that in your documents"

HIT, SEMANTIC_HIT, MISS, BYPASS = "hit", "semantic-hit", "miss", "bypass"


class CachedAnswer(BaseModel):
    """What the cache stores for one search: the answer and its sources."""

    answer: str
    hits: list[SearchHit]


class _Entry(CachedAnswer):
    """A stored value: the answer plus the checks made when it is read back."""

    v: int
    user_id: str
    case: str


class _SemanticEntry(_Entry):
    fp: str
    q: str  # the question as asked, for the lexical guard
    at: float  # write time (epoch seconds): the entry is ignored after QUERY_CACHE_TTL_SECONDS
    emb: str  # base64 of float32 little-endian


@dataclass
class CacheContext:
    """Everything one search needs to read and write its cache entries, plus its time budget
    and the counter events it collected (written by `flush`, off the request's critical path)."""

    user_id: str
    case: str
    version: int
    fingerprint: str
    exact_key: str
    semantic_key: str
    question: str  # the question as asked
    spent: float = 0.0  # seconds of Redis time used so far by this search
    over_budget: bool = False
    events: list[str] = field(default_factory=list)


@dataclass
class Lookup:
    """What the single lookup round trip returned (empty when Redis could not answer)."""

    exact: CachedAnswer | None = None
    semantic_raw: list[Any] = field(default_factory=list)
    unavailable: bool = False  # Redis could not answer: the search runs as if there were no cache


def _digest(text: str, length: int = 32) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:length]


def normalise_question(query: str) -> str:
    """Case, width and whitespace differences do not make a different question."""
    return " ".join(unicodedata.normalize("NFKC", query).casefold().split())


def settings_fingerprint(top_k: int) -> str:
    """Hash of everything besides user, case, documents and question that shapes an answer
    (top_k, retrieval and re-rank settings, the embedding and answer models, the system
    prompt): changing any of them makes old entries unreachable."""
    from app.services.rag import SYSTEM_PROMPT  # lazy: keeps the worker's imports small

    material = {
        "top_k": top_k,
        "candidates": settings.retrieval_candidates,
        "rrf_k": settings.rrf_k,
        "bm25": [settings.bm25_k1, settings.bm25_b],
        "ef": settings.hnsw_ef_search,
        "rerank": [settings.rerank_enabled, settings.rerank_model, settings.rerank_candidates],
        "embedding": [settings.hf_embedding_model, settings.embedding_dim],
        "llm": settings.gemini_model,
        "prompt": _digest(SYSTEM_PROMPT, 16),
    }
    return _digest(json.dumps(material, sort_keys=True), 16)


def cacheable(response: SearchResponse) -> bool:
    """False for an empty retrieval and for the "not found in your documents" answer: those
    depend on what is uploaded next, so they are never stored."""
    answer = response.answer.strip()
    return bool(response.hits) and bool(answer) and _NOT_FOUND_MARKER not in answer.lower()


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0 or not math.isfinite(na * nb):
        return -1.0
    return float(np.dot(a, b) / (na * nb))


def _pack(vec: list[float] | np.ndarray) -> str:
    return base64.b64encode(np.asarray(vec, dtype="<f4").tobytes()).decode("ascii")


def _unpack(text: str) -> np.ndarray | None:
    try:
        arr = np.frombuffer(base64.b64decode(text, validate=True), dtype="<f4")
    except Exception:  # noqa: BLE001 - poisoned value
        return None
    if arr.shape != (settings.embedding_dim,) or not np.all(np.isfinite(arr)):
        return None
    return arr


class QueryCache:
    def __init__(self, gate: RedisGate | None = None) -> None:
        self._gate = gate if gate is not None else redis_gate
        self.counts: Counter[str] = Counter()  # this process only, all users (logged, no user data)
        self._user_counts: OrderedDict[str, Counter[str]] = OrderedDict()  # this process, per user
        # Cache-only cooldown (T-B1-11): set when one search spends the cache's time budget.
        # It is NOT the gate's breaker, so the shared rate limiters keep using Redis.
        self._skip_until = 0.0

    # ---- switches ------------------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return settings.query_cache_enabled and self._gate.configured

    @property
    def cooling_down(self) -> bool:
        """True while the cache skips itself after a search spent its time budget."""
        return time.monotonic() < self._skip_until

    @property
    def semantic_enabled(self) -> bool:
        return (
            settings.query_cache_semantic_threshold < 1.0
            and settings.query_cache_max_entries_per_user > 0
        )

    # ---- counters ------------------------------------------------------------------------
    def _count_here(self, user_id: str, events: list[str]) -> None:
        per_user = self._user_counts.get(user_id)
        if per_user is None:
            per_user = self._user_counts[user_id] = Counter()
            while len(self._user_counts) > _MAX_TRACKED_USERS:
                self._user_counts.popitem(last=False)
        else:
            self._user_counts.move_to_end(user_id)
        for event in events:
            self.counts[event] += 1
            per_user[event] += 1
            if event in (HIT, SEMANTIC_HIT, MISS, BYPASS):
                log.info(
                    "query cache %s (this process: %d hits, %d semantic hits, %d misses)",
                    event, self.counts[HIT], self.counts[SEMANTIC_HIT], self.counts[MISS],
                )

    def record_events(self, user_id: object, events: list[str]) -> None:
        """Count events for one user here and in Redis (shared by all processes), in one round
        trip. Meant for a background task: it is not part of the search's time. Never raises."""
        if not events:
            return
        uid = str(user_id)
        self._count_here(uid, events)
        key = f"{key_prefix()}qcm:{uid}"
        tally = Counter(events)

        def write(client: Any) -> None:
            pipe = client.pipeline(transaction=False)
            for event, n in tally.items():
                pipe.hincrby(key, event, n)
            pipe.expire(key, _COUNTER_TTL)
            pipe.execute()

        with suppress(RedisUnavailableError):
            self._gate.call(write)

    def flush(self, ctx: CacheContext) -> None:
        """Write the events a search collected (see `record_events`)."""
        events, ctx.events = ctx.events, []
        self.record_events(ctx.user_id, events)

    def stats(self, user_id: object) -> dict[str, Any]:
        """The counters of ONE user for the metrics endpoint: from Redis when it is up (all API
        processes since the user's counters were last written), else this process's own."""
        uid = str(user_id)
        shared: dict[str, int] | None = None
        try:
            raw = self._gate.call(lambda c: c.hgetall(f"{key_prefix()}qcm:{uid}"))
            shared = {str(k): int(v) for k, v in raw.items()}
        except (RedisUnavailableError, ValueError, TypeError, AttributeError):
            shared = None
        source = shared if shared is not None else dict(self._user_counts.get(uid, {}))
        served = source.get(HIT, 0) + source.get(SEMANTIC_HIT, 0)
        lookups = served + source.get(MISS, 0)
        return {
            "enabled": self.enabled,
            "redis": self._gate.status(),
            "scope": "all processes" if shared is not None else "this process",
            "hits": source.get(HIT, 0),
            "semantic_hits": source.get(SEMANTIC_HIT, 0),
            "misses": source.get(MISS, 0),
            "bypassed": source.get(BYPASS, 0),
            "stored": source.get("store", 0),
            "not_stored": source.get("not-stored", 0),
            "bad_values": source.get("bad-value", 0),
            "hit_ratio": round(served / lookups, 4) if lookups else None,
            "semantic_threshold": settings.query_cache_semantic_threshold,
            "ttl_seconds": settings.query_cache_ttl_seconds,
            "this_process": dict(self._user_counts.get(uid, {})),
        }

    # ---- the time budget -----------------------------------------------------------------
    def _timed(self, ctx: CacheContext, fn: Any) -> Any:
        """Run one Redis call for this search and charge its time to the search's budget. Once
        the budget is spent the cache skips itself for REDIS_COOLDOWN_SECONDS (a cache-only
        cooldown; the gate's breaker, which the rate limiters use, stays closed, T-B1-11) and
        every later cache call of this search is skipped."""
        if ctx.over_budget:
            raise RedisUnavailableError("cache time budget spent")
        if request_budget_spent():  # the request's whole Redis budget is used up
            ctx.over_budget = True
            self._skip_until = time.monotonic() + settings.redis_cooldown_seconds
            raise RedisUnavailableError("request Redis time budget spent")
        started = time.monotonic()
        try:
            return self._gate.call(fn)
        finally:
            ctx.spent += time.monotonic() - started
            if ctx.spent * 1000.0 > settings.query_cache_budget_ms:
                ctx.over_budget = True
                self._skip_until = time.monotonic() + settings.redis_cooldown_seconds

    # ---- lookups -------------------------------------------------------------------------
    def begin(
        self, user_id: object, case_id: str | None, query: str, top_k: int, docs_version: int,
        *, tags: list[str] | None = None, source: str | None = None,
    ) -> CacheContext | None:
        """Build the keys for one search, or None when the cache cannot be used right now
        (disabled, Redis down or in its cooldown). `docs_version` is the user's
        `users.docs_version`, read before the search retrieves anything. `tags` and `source` are
        the search filters (CC-034): they are part of the scope slot of the key, so an answer
        for one filter is never served for another. No Redis call here."""
        if not self.enabled or self._gate.cooling_down or self.cooling_down:
            return None
        try:
            uid = str(user_id)
            version = int(docs_version)
            case = _digest(case_id) if case_id else "-"
            if tags or source:  # filters narrow what is searched: same slot rules as the case
                wanted = json.dumps([sorted(set(tags or [])), source or ""])
                case = f"{case}.{_digest(wanted, 12)}"
            fp = settings_fingerprint(top_k)
            p = key_prefix()
            question = _digest(normalise_question(query))
            return CacheContext(
                user_id=uid,
                case=case,
                version=version,
                fingerprint=fp,
                exact_key=f"{p}qc:{uid}:{case}:{version}:{fp}:{question}",
                semantic_key=f"{p}qcs:{uid}:{version}",
                question=query,
            )
        except Exception:  # noqa: BLE001
            log.exception("Query cache: could not build the cache keys; skipping the cache")
            return None

    def _parse(
        self, model: type[_Entry], raw: Any, ctx: CacheContext, *, any_case: bool = False
    ) -> Any:
        """A valid entry for exactly this user (and case, unless `any_case`), else None:
        a poisoned value."""
        if not isinstance(raw, str | bytes) or len(raw) > _MAX_VALUE_BYTES:
            return None
        try:
            entry = model.model_validate_json(raw)
        except (ValidationError, ValueError):
            return None
        if entry.v != _VALUE_VERSION or entry.user_id != ctx.user_id:
            return None
        if not any_case and entry.case != ctx.case:
            return None
        return entry

    def fetch(self, ctx: CacheContext) -> Lookup:
        """The one lookup round trip of a search: the exact entry and, when semantic matching
        is on, the user's semantic list, in one pipeline. Anything that goes wrong is an empty
        result (a miss); a wrongly typed list is deleted so it heals itself."""
        want_semantic = self.semantic_enabled

        def read(client: Any) -> list[Any]:
            pipe = client.pipeline(transaction=False)
            pipe.get(ctx.exact_key)
            if want_semantic:
                pipe.lrange(ctx.semantic_key, 0, -1)
            return pipe.execute(raise_on_error=False)

        try:
            results = self._timed(ctx, read)
        except RedisUnavailableError:
            return Lookup(unavailable=True)
        out = Lookup()
        raw_exact = results[0] if results else None
        if isinstance(raw_exact, Exception):
            ctx.events.append("bad-value")  # for example a list stored at the exact key
            self._forget(ctx, ctx.exact_key)
        elif raw_exact is not None:
            entry = self._parse(_Entry, raw_exact, ctx)
            if entry is None:
                ctx.events.append("bad-value")
            else:
                out.exact = CachedAnswer(answer=entry.answer, hits=entry.hits)
        if want_semantic and len(results) > 1:
            raws = results[1]
            if isinstance(raws, Exception):
                ctx.events.append("bad-value")
                self._forget(ctx, ctx.semantic_key)
            elif isinstance(raws, list):
                out.semantic_raw = raws
        return out

    def _forget(self, ctx: CacheContext, key: str) -> None:
        """Best effort: drop a key that holds the wrong type of value."""
        with suppress(RedisUnavailableError):
            self._timed(ctx, lambda c: c.delete(key))

    def match_semantic(
        self, ctx: CacheContext, found: Lookup, vec: list[float]
    ) -> CachedAnswer | None:
        """The stored answer whose question is most similar to `vec`, if the similarity reaches
        the threshold and the lexical guard agrees. Same user, case, documents version and
        settings only; entries older than the TTL are ignored. No Redis call."""
        if not self.semantic_enabled:
            return None
        now = time.time()
        ttl = settings.query_cache_ttl_seconds
        try:
            query = np.asarray(vec, dtype=np.float32)
            best: tuple[float, _SemanticEntry] | None = None
            for raw in found.semantic_raw:
                entry = self._parse(_SemanticEntry, raw, ctx, any_case=True)
                if entry is None or entry.at > now + _CLOCK_SKEW_SECONDS:
                    ctx.events.append("bad-value")
                    continue
                if entry.case != ctx.case or entry.fp != ctx.fingerprint:
                    continue  # another case or other settings: valid, just not for this search
                if now - entry.at >= ttl:
                    continue  # past its own TTL (the list as a whole lives longer)
                emb = _unpack(entry.emb)
                if emb is None or emb.shape != query.shape:
                    ctx.events.append("bad-value")
                    continue
                score = cosine(query, emb)
                if (
                    score >= settings.query_cache_semantic_threshold
                    and (best is None or score > best[0])
                    and may_share_answer(entry.q, ctx.question)
                ):
                    best = (score, entry)
        except Exception:  # noqa: BLE001
            log.exception("Query cache: semantic lookup failed; treating it as a miss")
            return None
        if best is None:
            return None
        return CachedAnswer(answer=best[1].answer, hits=best[1].hits)

    # Convenience wrappers (one lookup each); the search route uses `fetch` + `match_semantic`.
    def get_exact(self, ctx: CacheContext) -> CachedAnswer | None:
        return self.fetch(ctx).exact

    def get_semantic(self, ctx: CacheContext, vec: list[float]) -> CachedAnswer | None:
        return self.match_semantic(ctx, self.fetch(ctx), vec)

    # ---- store ---------------------------------------------------------------------------
    def store(
        self, ctx: CacheContext, response: SearchResponse, vec: list[float] | None
    ) -> bool:
        """Store one finished answer, in one round trip. The caller has already decided it may
        be cached (`cacheable`, no unfinished documents). Never raises."""
        try:
            base = {
                "v": _VALUE_VERSION,
                "user_id": ctx.user_id,
                "case": ctx.case,
                "answer": response.answer,
                "hits": [h.model_dump(mode="json") for h in response.hits],
            }
            exact = json.dumps(base, separators=(",", ":"))
            if len(exact) > _MAX_VALUE_BYTES:
                return False
            semantic = None
            if vec is not None and self.semantic_enabled:
                semantic = json.dumps(
                    {**base, "fp": ctx.fingerprint, "q": ctx.question, "at": time.time(),
                     "emb": _pack(vec)},
                    separators=(",", ":"),
                )
            ttl = settings.query_cache_ttl_seconds
            keep = settings.query_cache_max_entries_per_user

            def write(client: Any) -> None:
                pipe = client.pipeline(transaction=False)
                pipe.set(ctx.exact_key, exact, ex=ttl)
                if semantic is not None:
                    pipe.lpush(ctx.semantic_key, semantic)
                    pipe.ltrim(ctx.semantic_key, 0, keep - 1)
                    # The list as a whole may outlive one entry by up to a TTL; each entry
                    # carries its own write time and is ignored after the TTL (T-B1-3).
                    pipe.expire(ctx.semantic_key, ttl)
                pipe.execute()

            self._timed(ctx, write)
        except RedisUnavailableError:
            return False
        except Exception:  # noqa: BLE001
            log.exception("Query cache: could not store an answer")
            return False
        return True


query_cache = QueryCache()
