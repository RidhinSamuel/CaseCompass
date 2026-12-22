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
