"""Query cache for `POST /api/search`, stored in Redis (CC-061).

What is cached: the final answer, its sources (hits with their text and scores) of one search,
for one user. Nothing else, and never anything for a failed or empty search (see `cacheable`).

Keys (all start with `cc:{APP_ENV}:`; no question text, no case id, no secrets, only hashes):

    qcv:{user_id}                         the user's "documents version" (an opaque token)
    qc:{user_id}:{case}:{version}:{settings}:{question}   one exact entry (JSON, with a TTL)
    qcs:{user_id}:{version}               bounded list of recent (embedding, answer) entries
    qcm                                   hit / miss counters (hash)

Invalidation without scanning: the version token is part of every key. Uploading, deleting,
retrying or finishing the ingestion of one of the user's documents replaces the token
(`bump_docs_version`, called by the API and by the ingest worker after the database commit), so
every earlier entry of that user simply stops being found and ages out (TTL, or LRU eviction when
Redis is full). The token is random, not a counter, so a version key that Redis evicted can never
come back as a number an old entry still carries.

Lookup order: exact entry (a hash of the normalised question), then, if enabled, the semantic list:
the question is embedded with the same MiniLM embedder retrieval uses and an entry of the same
user, case, version and settings is reused when its cosine similarity is at least
`QUERY_CACHE_SEMANTIC_THRESHOLD`. The list keeps the newest `QUERY_CACHE_MAX_ENTRIES_PER_USER`
entries (it is scanned in full: this is not a vector index).

Safety rules:
- Fail open: any Redis problem, and any problem reading or parsing a value, is a cache miss.
  Nothing in this module raises to the caller.
- A stored value carries its `user_id` and is checked against the caller's on every read, on top
  of the user id being in the key. A value of the wrong type, bad JSON, wrong shape or wrong
  embedding is ignored.
- A cached answer is only valid for the documents it was computed from, so the route does not
  store one while any of the user's documents (in that case) is still pending or processing.
"""
import base64
import hashlib
import json
import logging
import math
import unicodedata
import uuid
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

import numpy as np
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.core.redis_client import RedisGate, RedisUnavailableError, key_prefix, redis_gate
from app.schemas.document import SearchHit, SearchResponse

log = logging.getLogger(__name__)

_VALUE_VERSION = 1
# The version key outlives every entry (entries live at most QUERY_CACHE_TTL_SECONDS).
_VERSION_KEY_TTL = 30 * 24 * 3600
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
    emb: str  # base64 of float32 little-endian


@dataclass(frozen=True)
class CacheContext:
    """Everything one search needs to read and write its cache entries."""

    user_id: str
    case: str
    version: str
    fingerprint: str
    exact_key: str
    semantic_key: str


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
        self.counts: Counter[str] = Counter()  # this process only

    # ---- switches ------------------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return settings.query_cache_enabled and self._gate.configured

    @property
    def semantic_enabled(self) -> bool:
        return (
            settings.query_cache_semantic_threshold < 1.0
            and settings.query_cache_max_entries_per_user > 0
        )

    # ---- counters ------------------------------------------------------------------------
    def record(self, event: str) -> None:
        """Count an event here and in Redis (shared by all processes). Never raises.
        The outcome of each search (hit, semantic-hit, miss, bypass) is also logged, with the
        running totals of this process; no user, case or question data."""
        self.counts[event] += 1
        if event in (HIT, SEMANTIC_HIT, MISS, BYPASS):
            log.info(
                "query cache %s (this process: %d hits, %d semantic hits, %d misses)",
                event, self.counts[HIT], self.counts[SEMANTIC_HIT], self.counts[MISS],
            )
        with suppress(RedisUnavailableError):
            self._gate.call(lambda c: c.hincrby(f"{key_prefix()}qcm", event, 1))

    def stats(self) -> dict[str, Any]:
        """Counters for the metrics endpoint: global ones from Redis when it is up (all
        processes since it started, or since the counters were last cleared), plus this
        process's own. Contains no user data."""
        shared: dict[str, int] | None = None
        try:
            raw = self._gate.call(lambda c: c.hgetall(f"{key_prefix()}qcm"))
            shared = {str(k): int(v) for k, v in raw.items()}
        except (RedisUnavailableError, ValueError, TypeError):
            shared = None
        source = shared if shared is not None else dict(self.counts)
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
            "this_process": dict(self.counts),
        }

    # ---- documents version ---------------------------------------------------------------
    def bump_docs_version(self, user_id: object) -> bool:
        """Invalidate every cached answer of this user. Call after the database commit.
        Returns False (and logs) if Redis could not be told; never raises."""
        if not self.enabled:
            return False
        token = uuid.uuid4().hex[:16]
        key = f"{key_prefix()}qcv:{user_id}"
        try:
            self._gate.call(lambda c: c.set(key, token, ex=_VERSION_KEY_TTL))
        except RedisUnavailableError:
            log.warning("Could not invalidate the query cache for a user; entries age out by TTL")
            return False
        return True

    def _docs_version(self, user_id: str) -> str:
        key = f"{key_prefix()}qcv:{user_id}"

        def read(client: Any) -> str:
            value = client.get(key)
            if value is None:
                client.set(key, uuid.uuid4().hex[:16], nx=True, ex=_VERSION_KEY_TTL)
                value = client.get(key)
            if not isinstance(value, str) or not value or len(value) > 64:
                raise ValueError("bad version value")
            return value

        return self._gate.call(read)

    # ---- lookups -------------------------------------------------------------------------
    def begin(
        self, user_id: object, case_id: str | None, query: str, top_k: int
    ) -> CacheContext | None:
        """Build the keys for one search, or None when the cache cannot be used right now
        (disabled, Redis down)."""
        if not self.enabled:
            return None
        try:
            uid = str(user_id)
            version = self._docs_version(uid)
            case = _digest(case_id) if case_id else "-"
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
            )
        except (RedisUnavailableError, ValueError):
            return None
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

    def get_exact(self, ctx: CacheContext) -> CachedAnswer | None:
        try:
            raw = self._gate.call(lambda c: c.get(ctx.exact_key))
        except RedisUnavailableError:
            return None
        if raw is None:
            return None
        entry = self._parse(_Entry, raw, ctx)
        if entry is None:
            self.record("bad-value")
            return None
        return CachedAnswer(answer=entry.answer, hits=entry.hits)

    def get_semantic(self, ctx: CacheContext, vec: list[float]) -> CachedAnswer | None:
        """The stored answer whose question is most similar to `vec`, if the similarity reaches
        the threshold. Same user, case, documents version and settings only."""
        if not self.semantic_enabled:
            return None
        try:
            raws = self._gate.call(lambda c: c.lrange(ctx.semantic_key, 0, -1))
        except RedisUnavailableError:
            return None
        try:
            query = np.asarray(vec, dtype=np.float32)
            best: tuple[float, _SemanticEntry] | None = None
            for raw in raws if isinstance(raws, list) else []:
                entry = self._parse(_SemanticEntry, raw, ctx, any_case=True)
                if entry is None:
                    self.record("bad-value")
                    continue
                if entry.case != ctx.case or entry.fp != ctx.fingerprint:
                    continue  # another case or other settings: valid, just not for this search
                emb = _unpack(entry.emb)
                if emb is None or emb.shape != query.shape:
                    self.record("bad-value")
                    continue
                score = cosine(query, emb)
                if score >= settings.query_cache_semantic_threshold and (
                    best is None or score > best[0]
                ):
                    best = (score, entry)
        except Exception:  # noqa: BLE001
            log.exception("Query cache: semantic lookup failed; treating it as a miss")
            return None
        if best is None:
            return None
        return CachedAnswer(answer=best[1].answer, hits=best[1].hits)

    # ---- store ---------------------------------------------------------------------------
    def store(
        self, ctx: CacheContext, response: SearchResponse, vec: list[float] | None
    ) -> bool:
        """Store one finished answer. The caller has already decided it may be cached
        (`cacheable`, no unfinished documents). Never raises."""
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
                    {**base, "fp": ctx.fingerprint, "emb": _pack(vec)},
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
                    pipe.expire(ctx.semantic_key, ttl)
                pipe.execute()

            self._gate.call(write)
        except RedisUnavailableError:
            return False
        except Exception:  # noqa: BLE001
            log.exception("Query cache: could not store an answer")
            return False
        return True


query_cache = QueryCache()
