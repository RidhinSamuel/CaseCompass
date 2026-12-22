"""Sliding-window rate limiting: shared through Redis when it is available, else in process.

A limiter created with a `name` keeps its counters in Redis (one sorted set per key, updated by
a small Lua script, so the check and the record are one atomic step and every API process and
replica enforces ONE combined limit, CC-063). The timestamps come from the Redis server clock,
so replicas with different clocks agree.

If Redis is not configured, unreachable, or errors, the limiter uses this process's own memory
instead (and `core/redis_client.py` logs the outage once a minute). It never lets a request
through unlimited because Redis is down: with N processes the limit is then up to N times the
setting, until Redis is back. A limiter without a `name` is purely in process (its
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

# KEYS[1] = sorted set of hit timestamps (ms). ARGV = window ms, limit, record (1/0), member.
# Returns -1 when a hit is allowed (and recorded when `record` is 1), else the ms to wait.
_LUA = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
local window = tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[2]) then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  local wait = tonumber(oldest[2]) + window - now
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
        self._hits: dict[str, deque[tuple[float, str]]] = {}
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

        def run(client: Any) -> int:
            script = client.register_script(_LUA)
            return int(script(keys=[redis_key],
                              args=[window_ms, self.limit, 1 if record else 0, member]))

        try:
            wait_ms = self._gate.call(run)
        except RedisUnavailableError:
            return False, None
        return True, (None if wait_ms < 0 else wait_ms / 1000.0)

    # ---- public contract -----------------------------------------------------------------
    def hit(self, key: str) -> float | None:
        """Record a hit for `key`.

        Returns None when the hit is allowed, otherwise the number of seconds
        until the next hit would be allowed (the hit is then not recorded).
        """
        return self.reserve(key)[0]

    def reserve(self, key: str) -> tuple[float | None, str | None]:
        """Like `hit`, and also returns a ticket for the recorded hit (None when nothing was
        recorded). `release(key, ticket)` takes that one hit back. Check and record are one
        atomic step, so parallel callers can never record more than `limit` hits (T-A5-1)."""
        if self.limit <= 0:
            return None, None
        ticket = uuid.uuid4().hex
        used, wait = self._shared(key, record=True, member=ticket)
        if used:
            return wait, (ticket if wait is None else None)
        wait = self._local_hit(key, ticket)
        return wait, (ticket if wait is None else None)

    def release(self, key: str, ticket: str | None) -> None:
        """Take back one hit recorded by `reserve` (a successful login is not a failure).
        Only that hit is removed, never another caller's."""
        if ticket is None:
            return
        with self._lock:
            hits = self._hits.get(key)
            if hits:
                for entry in list(hits):
                    if entry[1] == ticket:
                        hits.remove(entry)
        if self._name is not None:
            with suppress(RedisUnavailableError):
                self._gate.call(lambda c: c.zrem(self._redis_key(key), ticket))

    def _local_hit(self, key: str, ticket: str = "") -> float | None:
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0][0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(hits[0][0] + self.window - now, 0.0)
            hits.append((now, ticket))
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
            while hits and hits[0][0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(hits[0][0] + self.window - now, 0.0)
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
