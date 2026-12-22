"""Sliding-window rate limiting: shared through Redis when it is available, else in process.

A limiter created with a `name` keeps its counters in Redis (one sorted set per key, updated by
a small Lua script, so the check and the record are one atomic step and every API process and
replica enforces ONE combined limit, CC-063). The timestamps come from the Redis server clock,
so replicas with different clocks agree.

If Redis is not configured, unreachable, or errors, the limiter uses this process's own memory
instead (and `core/redis_client.py` logs the outage once a minute). It never lets a request
through unlimited because Redis is down: with N processes the limit is then up to N times the
setting, until Redis is back. Hits counted in memory during such a stretch still count against
the limit once Redis answers again (until they leave the window); the other direction is not
covered: hits recorded in Redis before an outage are unknown to the in-process count, so a
breaker that opens mid-window can still allow up to `limit` more hits in this process. A limiter without a `name` is purely in process (its
`clock` is only used there).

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
# hits this process counted in memory while Redis was skipped and that are still inside the
# window (D7: they count against the limit, so a breaker that closes mid-window does not give a
# fresh allowance), ms until the oldest of those expires.
# Returns -1 when a hit is allowed (and recorded when `record` is 1), else the ms to wait.
_LUA = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
local window = tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local used = redis.call('ZCARD', KEYS[1])
if used + tonumber(ARGV[5]) >= tonumber(ARGV[2]) then
  local wait = tonumber(ARGV[6])
  if used > 0 then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    local w = tonumber(oldest[2]) + window - now
    if tonumber(ARGV[5]) == 0 or w < wait then wait = w end
  end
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
# ARGV = member, then (window ms, limit) per key. Nothing is recorded unless every limit allows
# the hit. Returns {-1, 0} when allowed, else {index of the first limit that refuses, wait ms}.
_LUA_ALL = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
for i = 1, #KEYS do
  local window = tonumber(ARGV[2 * i])
  local limit = tonumber(ARGV[2 * i + 1])
  redis.call('ZREMRANGEBYSCORE', KEYS[i], '-inf', now - window)
  if redis.call('ZCARD', KEYS[i]) >= limit then
    local oldest = redis.call('ZRANGE', KEYS[i], 0, 0, 'WITHSCORES')
    local wait = tonumber(oldest[2]) + window - now
    if wait < 0 then wait = 0 end
    return {i - 1, wait}
  end
end
for i = 1, #KEYS do
  redis.call('ZADD', KEYS[i], now, ARGV[1])
  redis.call('PEXPIRE', KEYS[i], tonumber(ARGV[2 * i]))
end
return {-1, 0}
"""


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
            args += [max(1, int(lim.window * 1000)), lim.limit]

        def run(client: Any) -> list[int]:
            return [int(v) for v in client.register_script(_LUA_ALL)(keys=keys, args=args)]

        try:
            idx, wait_ms = first._gate.call(run)
        except RedisUnavailableError:
            pass
        else:
            return None if idx < 0 else (active[idx][0], wait_ms / 1000.0)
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
        self._lock = threading.Lock()

    # ---- Redis side ----------------------------------------------------------------------
    def _redis_key(self, key: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:32]
        return f"{key_prefix()}rl:{self._name}:{digest}"

    def _shared(self, key: str, record: bool) -> tuple[bool, float | None]:
        """(used Redis?, wait). `used` is False when this call must be counted in process."""
        if self._name is None:
            return False, None
        redis_key = self._redis_key(key)
        window_ms = max(1, int(self.window * 1000))
        member = uuid.uuid4().hex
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

    # ---- public contract -----------------------------------------------------------------
    def hit(self, key: str) -> float | None:
        """Record a hit for `key`.

        Returns None when the hit is allowed, otherwise the number of seconds
        until the next hit would be allowed (the hit is then not recorded).
        """
        if self.limit <= 0:
            return None
        used, wait = self._shared(key, record=True)
        if used:
            return wait
        return self._local_hit(key)

    def _local_hit(self, key: str) -> float | None:
        now = self._clock()
        with self._lock:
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
                return int(self._gate.call(
                    lambda c: c.register_script(_LUA_COUNT)(keys=[redis_key], args=[window_ms])
                ))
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
