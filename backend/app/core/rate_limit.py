"""Sliding-window rate limiting: shared through Redis when it is available, else in process.

A limiter created with a `name` keeps its counters in Redis (one sorted set per key, updated by
a small Lua script, so the check and the record are one atomic step and every API process and
replica enforces ONE combined limit, CC-063). The timestamps come from the Redis server clock,
so replicas with different clocks agree.

If Redis is not configured, unreachable, or errors, the limiter uses this process's own memory
instead (and `core/redis_client.py` logs the outage once a minute). It never lets a request
through unlimited because Redis is down: with N processes the limit is then up to N times the
setting, until Redis is back. Every allowed hit is also mirrored in this process's memory (at
most `limit` timestamps per key; keys whose window passed are dropped, and the table holds at
most 20,000 keys), and a hit is refused when EITHER the Redis count or the in-process count has
reached the limit. So a breaker that opens or closes in the middle of a window (a slow cache
lookup trips it) neither forgets what Redis knew nor what this process counted meanwhile. The
bound that remains: after an outage each of N processes still counts only its own hits, so one
window can see up to N x limit hits (never more than limit per process). A limiter without a
`name` is purely in process (its `clock` is only used there).

Keys in Redis are hashed (`cc:{env}:rl:{name}:{sha256(key)}`): emails and IPs never appear in
them.
"""
import hashlib
import logging
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from contextlib import suppress
from typing import Any

from app.core.redis_client import RedisGate, RedisUnavailableError, key_prefix, redis_gate

log = logging.getLogger(__name__)

# KEYS[1] = sorted set of hit timestamps (ms). ARGV = window ms, limit, record (1/0), member,
# the hits THIS process has counted for the key inside the window (every allowed hit is mirrored
# in memory, so this is the larger of "what Redis may have lost" and what it knows, D7), and the
# ms until the oldest of them expires. The hit is refused when either count reaches the limit.
# Returns -1 when a hit is allowed (and recorded when `record` is 1), else the ms to wait.
_LUA = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local used = redis.call('ZCARD', KEYS[1])
local mine = tonumber(ARGV[5])
if used >= limit or mine >= limit then
  local wait = 0
  if used >= limit then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    wait = tonumber(oldest[2]) + window - now
  end
  if mine >= limit and tonumber(ARGV[6]) > wait then wait = tonumber(ARGV[6]) end
  if wait < 0 then wait = 0 end
  return wait
end
if ARGV[3] == '1' then
  redis.call('ZADD', KEYS[1], now, ARGV[4])
  redis.call('PEXPIRE', KEYS[1], window)
end
return -1
"""
# KEYS[1] = sorted set, ARGV[1] = window ms. Returns the number of hits still inside the window.
_LUA_COUNT = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - tonumber(ARGV[1]))
return redis.call('ZCARD', KEYS[1])
"""

# Several limits for one key in ONE round trip (T-B1-6). KEYS = one sorted set per limit,
# ARGV = member, then (window ms, limit, hits this process counted, ms until the oldest expires)
# per key. Nothing is recorded unless every limit allows the hit. Returns {-1, 0} when allowed,
# else {index of the first limit that refuses, wait ms}.
_LUA_ALL = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
for i = 1, #KEYS do
  local base = 4 * (i - 1) + 1
  local window = tonumber(ARGV[base + 1])
  local limit = tonumber(ARGV[base + 2])
  local mine = tonumber(ARGV[base + 3])
  redis.call('ZREMRANGEBYSCORE', KEYS[i], '-inf', now - window)
  local used = redis.call('ZCARD', KEYS[i])
  if used >= limit or mine >= limit then
    local wait = 0
    if used >= limit then
      local oldest = redis.call('ZRANGE', KEYS[i], 0, 0, 'WITHSCORES')
      wait = tonumber(oldest[2]) + window - now
    end
    if mine >= limit and tonumber(ARGV[base + 4]) > wait then wait = tonumber(ARGV[base + 4]) end
    if wait < 0 then wait = 0 end
    return {i - 1, wait}
  end
end
for i = 1, #KEYS do
  redis.call('ZADD', KEYS[i], now, ARGV[1])
  redis.call('PEXPIRE', KEYS[i], tonumber(ARGV[4 * (i - 1) + 2]))
end
return {-1, 0}
"""


# The in-memory mirror holds at most `limit` timestamps per key. Keys whose window has passed are
# dropped when the table grows past _gc_at, and the table never holds more than _MAX_KEYS keys
# (the oldest inserted are evicted first; Redis, when it answers, still enforces their limit).
_GC_MIN = 1024
_MAX_KEYS = 20000


def hit_all(limiters: "list[SlidingWindowLimiter]", key: str) -> tuple[int, float] | None:
    """Record one hit for `key` on every limiter, or on none. Returns None when all allow it,
    else (index of the limiter that refused, seconds to wait).

    When every enabled limiter is shared through the same Redis this is ONE round trip (a
    slow Redis costs a search one call, not one per limit, T-B1-6). Otherwise, or when Redis
    cannot answer, each limiter is hit in turn as before (in process counting as the fallback).
    """
    active = [(i, lim) for i, lim in enumerate(limiters) if lim.limit > 0]
    if not active:
        return None
    first = active[0][1]
    if all(lim._name is not None and lim._gate is first._gate for _, lim in active):
        keys = [lim._redis_key(key) for _, lim in active]
        args: list[Any] = [uuid.uuid4().hex]
        for _, lim in active:
            mine, mine_wait = lim._local_active(key)
            args += [max(1, int(lim.window * 1000)), lim.limit, mine, int(mine_wait * 1000)]

        def run(client: Any) -> list[int]:
            return [int(v) for v in client.register_script(_LUA_ALL)(keys=keys, args=args)]

        try:
            idx, wait_ms = first._gate.call(run)
        except RedisUnavailableError:
            pass
        else:
            if idx < 0:
                done: list[tuple[SlidingWindowLimiter, float]] = []
                for i, lim in active:
                    stamp = lim._clock()
                    late = lim._mirror(key, stamp)
                    if late is not None:  # this process allowed enough meanwhile: undo, refuse
                        for earlier, st in done:
                            earlier._unmirror(key, st)
                        for _, other in active:
                            other._forget_member(key, args[0])
                        return i, late
                    done.append((lim, stamp))
                return None
            return active[idx][0], wait_ms / 1000.0
    for i, lim in active:
        wait = lim.hit(key)
        if wait is not None:
            return i, wait
    return None


class SlidingWindowLimiter:
    """Allow at most `limit` hits per `window_seconds` for each key.

    A limit of 0 (or less) disables the limiter. `name` makes the counters shared through
    Redis (see the module docstring); without it the limiter is in process only.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
        *,
        name: str | None = None,
        gate: RedisGate | None = None,
    ) -> None:
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._name = name
        self._gate = gate if gate is not None else redis_gate
        self._hits: dict[str, deque[float]] = {}
        self._gc_at = _GC_MIN
        self._lock = threading.Lock()

    # ---- Redis side ----------------------------------------------------------------------
    def _redis_key(self, key: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:32]
        return f"{key_prefix()}rl:{self._name}:{digest}"

    def _shared(
        self, key: str, record: bool, member: str | None = None
    ) -> tuple[bool, float | None]:
        """(used Redis?, wait). `used` is False when this call must be counted in process."""
        if self._name is None:
            return False, None
        redis_key = self._redis_key(key)
        window_ms = max(1, int(self.window * 1000))
        member = member or uuid.uuid4().hex
        local_hits, local_wait = self._local_active(key)

        def run(client: Any) -> int:
            script = client.register_script(_LUA)
            return int(script(keys=[redis_key],
                              args=[window_ms, self.limit, 1 if record else 0, member,
                                    local_hits, int(local_wait * 1000)]))

        try:
            wait_ms = self._gate.call(run)
        except RedisUnavailableError:
            return False, None
        return True, (None if wait_ms < 0 else wait_ms / 1000.0)

    def _local_active(self, key: str) -> tuple[int, float]:
        """(hits counted in this process that are still inside the window, seconds until the
        oldest expires). Non-zero only after a stretch in which Redis was skipped."""
        with self._lock:
            hits = self._hits.get(key)
            if not hits:
                return 0, 0.0
            now = self._clock()
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if not hits:
                return 0, 0.0
            return len(hits), max(hits[0] + self.window - now, 0.0)

    def _mirror(self, key: str, now: float | None = None) -> float | None:
        """Remember an allowed hit in memory (so the count survives Redis losing or skipping it),
        in ONE step with the check that this process has room for it (T-D8-1).

        The Redis answer is computed from a snapshot taken before the round trip; other threads
        may have counted hits in process meanwhile (the breaker was open for them). So the final
        decision is made here, under the lock, against what this process has allowed in the
        window. Returns None when the hit is recorded, else the seconds to wait (not recorded)."""
        now = self._clock() if now is None else now
        with self._lock:
            hits = self._hits.get(key)
            if hits is None:
                self._gc(now)
                hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(hits[0] + self.window - now, 0.0)
            hits.append(now)
            return None

    def _unmirror(self, key: str, stamp: float) -> None:
        with self._lock:
            hits = self._hits.get(key)
            if hits:
                with suppress(ValueError):
                    hits.remove(stamp)

    def _forget_member(self, key: str, member: str) -> None:
        """Best effort: take back a hit Redis recorded that this process then refused."""
        redis_key = self._redis_key(key)
        with suppress(RedisUnavailableError):
            self._gate.call(lambda c: c.zrem(redis_key, member))

    def _gc(self, now: float) -> None:
        """Called with the lock held when a new key is about to be added."""
        if len(self._hits) < self._gc_at:
            return
        for k in [k for k, h in self._hits.items() if not h or h[-1] <= now - self.window]:
            del self._hits[k]
        if len(self._hits) >= _MAX_KEYS:
            for k in list(self._hits)[: len(self._hits) // 10 + 1]:
                del self._hits[k]
        self._gc_at = min(_MAX_KEYS, max(_GC_MIN, 2 * len(self._hits)))

    # ---- public contract -----------------------------------------------------------------
    def hit(self, key: str) -> float | None:
        """Record a hit for `key`.

        Returns None when the hit is allowed, otherwise the number of seconds
        until the next hit would be allowed (the hit is then not recorded).
        """
        if self.limit <= 0:
            return None
        member = uuid.uuid4().hex
        used, wait = self._shared(key, record=True, member=member)
        if used:
            if wait is None:
                wait = self._mirror(key)
                if wait is not None:  # in-process hits made while the call was in flight
                    self._forget_member(key, member)
            return wait
        return self._local_hit(key)

    def _local_hit(self, key: str) -> float | None:
        now = self._clock()
        with self._lock:
            hits = self._hits.get(key)
            if hits is None:
                self._gc(now)
                hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(hits[0] + self.window - now, 0.0)
            hits.append(now)
            return None

    def check(self, key: str) -> float | None:
        """Like `hit` but records nothing: None if a hit would be allowed now,
        else the seconds until it would be. Used to count only failures."""
        if self.limit <= 0:
            return None
        used, wait = self._shared(key, record=False)
        if used:
            return wait
        return self._local_check(key)

    def _local_check(self, key: str) -> float | None:
        now = self._clock()
        with self._lock:
            hits = self._hits.get(key)
            if not hits:
                return None
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(hits[0] + self.window - now, 0.0)
            return None

    def count(self, key: str) -> int:
        """Hits recorded for `key` inside the window (shared through Redis when it answers)."""
        if self._name is not None:
            window_ms = max(1, int(self.window * 1000))
            redis_key = self._redis_key(key)
            try:
                return max(int(self._gate.call(
                    lambda c: c.register_script(_LUA_COUNT)(keys=[redis_key], args=[window_ms])
                )), self._local_active(key)[0])
            except RedisUnavailableError:
                pass
        now = self._clock()
        with self._lock:
            hits = self._hits.get(key)
            if not hits:
                return 0
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            return len(hits)

    def clear(self, key: str) -> None:
        """Forget all hits for `key` (in Redis too, when this limiter is shared)."""
        with self._lock:
            self._hits.pop(key, None)
        if self._name is not None:
            with suppress(RedisUnavailableError):
                self._gate.call(lambda c: c.delete(self._redis_key(key)))

    def reset(self) -> None:
        """Forget every key (tests). A shared limiter also deletes its Redis keys."""
        with self._lock:
            self._hits.clear()
        if self._name is not None:
            pattern = f"{key_prefix()}rl:{self._name}:*"

            def wipe(client: Any) -> None:
                for found in client.scan_iter(match=pattern, count=200):
                    client.delete(found)

            with suppress(RedisUnavailableError):
                self._gate.call(wipe)
