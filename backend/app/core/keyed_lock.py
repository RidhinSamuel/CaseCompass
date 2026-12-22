"""A lock per key (T-A5-1, T-A5-3): used by login so one account is checked one attempt at a time.

Why: failed logins are counted only after the password was checked. If many attempts for the
same account ran at once they would all pass the "not locked out yet" check before any failure
was recorded, so a parallel burst of guesses would beat the limit (T-A5-1). Serialising the
attempts of ONE account closes that gap, and it does not touch other accounts: sign-ins of
different users (an office behind one IP) never wait for each other, and correct parallel
logins of one account simply go one after the other instead of being refused (T-A5-3).

The lock is taken in this process (a `threading.Lock` per key) and, when Redis is available,
also in Redis (`SET NX PX`, released only by its owner), so several API processes agree too.
If Redis is down the in-process lock alone is used, like the rate limiters.
"""
import hashlib
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager, suppress

from app.core.redis_client import RedisGate, RedisUnavailableError, key_prefix, redis_gate

_RELEASE = (
    "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) else return 0 end"
)


class LockTimeoutError(Exception):
    """The lock was not free within the wait time."""


class KeyedLock:
    def __init__(self, name: str, *, hold_seconds: float = 30.0, gate: RedisGate | None = None):
        self._name = name
        self._hold_ms = int(hold_seconds * 1000)  # a crashed holder frees the Redis lock itself
        self._gate = gate if gate is not None else redis_gate
        self._guard = threading.Lock()
        self._locks: dict[str, tuple[threading.Lock, int]] = {}

    def _redis_key(self, key: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:32]
        return f"{key_prefix()}lock:{self._name}:{digest}"

    def _local(self, key: str) -> threading.Lock:
        with self._guard:
            lock, users = self._locks.get(key) or (threading.Lock(), 0)
            self._locks[key] = (lock, users + 1)
            return lock

    def _local_done(self, key: str) -> None:
        with self._guard:
            lock, users = self._locks[key]
            if users <= 1:
                del self._locks[key]
            else:
                self._locks[key] = (lock, users - 1)

    @contextmanager
    def hold(self, key: str, timeout: float = 10.0) -> Iterator[None]:
        """Hold the lock for `key`; raise LockTimeoutError if it is not free within `timeout`."""
        deadline = time.monotonic() + timeout
        local = self._local(key)
        if not local.acquire(timeout=timeout):
            self._local_done(key)
            raise LockTimeoutError(key)
        token = uuid.uuid4().hex
        redis_key = self._redis_key(key)
        have_redis = False
        try:
            while True:
                try:
                    got = self._gate.call(
                        lambda c: c.set(redis_key, token, nx=True, px=self._hold_ms)
                    )
                except RedisUnavailableError:
                    break  # this process's lock alone
                if got:
                    have_redis = True
                    break
                if time.monotonic() >= deadline:
                    raise LockTimeoutError(key)
                time.sleep(0.02)
            yield
        finally:
            if have_redis:
                with suppress(RedisUnavailableError):
                    self._gate.call(
                        lambda c: c.eval(_RELEASE, 1, redis_key, token)
                    )
            local.release()
            self._local_done(key)


# KEYS[1] = counter. ARGV[1] = ttl ms. Adds one and returns the new value; the TTL frees the
# count of a process that crashed while attempts were in flight.
_ENTER = "local n = redis.call('INCR', KEYS[1]); redis.call('PEXPIRE', KEYS[1], ARGV[1]); return n"
_LEAVE = (
    "local n = redis.call('DECR', KEYS[1]); "
    "if n <= 0 then redis.call('DEL', KEYS[1]) end; return n"
)


class InflightCounter:
    """How many attempts for one key are running right now (T-R1-2), in this process and, when
    Redis answers, across processes. Login uses it per client IP: failures are only counted
    after the slow password check, so a parallel spray at many different accounts would all pass
    the per-IP check before any failure was recorded."""

    def __init__(self, name: str, *, ttl_seconds: float = 60.0, gate: RedisGate | None = None):
        self._name = name
        self._ttl_ms = int(ttl_seconds * 1000)
        self._gate = gate if gate is not None else redis_gate
        self._guard = threading.Lock()
        self._local: dict[str, int] = {}

    def _redis_key(self, key: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8", "surrogatepass")).hexdigest()[:32]
        return f"{key_prefix()}inflight:{self._name}:{digest}"

    def enter(self, key: str) -> int:
        """Count this attempt in; return how many are running including it."""
        with self._guard:
            self._local[key] = self._local.get(key, 0) + 1
            local = self._local[key]
        redis_key = self._redis_key(key)
        try:
            shared = int(self._gate.call(
                lambda c: c.eval(_ENTER, 1, redis_key, self._ttl_ms)
            ))
        except RedisUnavailableError:
            return local
        return max(shared, local)

    def leave(self, key: str) -> None:
        with self._guard:
            left = self._local.get(key, 1) - 1
            if left > 0:
                self._local[key] = left
            else:
                self._local.pop(key, None)
        redis_key = self._redis_key(key)
        with suppress(RedisUnavailableError):
            self._gate.call(lambda c: c.eval(_LEAVE, 1, redis_key))

    @contextmanager
    def running(self, key: str) -> Iterator[int]:
        n = self.enter(key)
        try:
            yield n
        finally:
            self.leave(key)
