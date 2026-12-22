"""Optional Redis connection that never breaks the app (CC-060).

Redis serves two optional features: the search query cache (`services/cache.py`) and shared
rate-limit counters (`core/rate_limit.py`). Nothing that decides whether an answer is still valid
is kept here (the documents version is in Postgres), and the ingest worker does not use Redis. Neither may become a point of failure, so:

- `REDIS_URL` empty means "no Redis": every call raises `RedisUnavailableError` at once.
- Connect and command timeouts are short (`REDIS_TIMEOUT_SECONDS`) and redis-py's own retries are
  off, so a dead Redis costs a request at most that long.
- After a connection error, a timeout or a "still loading" reply a circuit breaker skips Redis
  for `REDIS_COOLDOWN_SECONDS`, so an outage does not add the timeout to every request. The first
  call after the cooldown probes Redis again. A *data* problem (a key of the wrong type, a value
  that cannot be parsed, a refused write because memory is full) fails that one call only and
  does not open the breaker: one poisoned key must not switch shared rate limits off (T-B1-4).
  The cache can also open it itself when Redis is too slow (`QUERY_CACHE_BUDGET_MS`, `trip`).
- The outage is logged as a warning at most once a minute, and a recovery once. Logs carry the
  host and port and the error class only, never the URL (it can hold the password), the error
  text or key or value contents.

Callers catch `RedisUnavailableError` and degrade: skip the cache, count in process.
The client is synchronous (`redis.Redis`): every caller is either a threadpool route, a
background task of one, or the in-process rate limiter, and none runs on the event loop.
"""
import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, TypeVar
from urllib.parse import urlsplit

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.core.config import settings

log = logging.getLogger(__name__)

T = TypeVar("T")

_WARN_EVERY_SECONDS = 60.0


class RedisUnavailableError(Exception):
    """Redis is not configured, is in its cooldown, or the call failed."""


class RedisDataError(RedisUnavailableError):
    """The call failed because of what is stored (wrong key type, unparseable value, memory
    full), not because Redis is unreachable. The breaker stays closed."""


class TooSlowError(Exception):
    """Named in the outage warning when a caller opens the breaker because replies are slow."""


# Errors that mean "Redis cannot be reached or is not ready": they open the circuit breaker.
# redis-py raises its own `ConnectionError` / `TimeoutError` (not the builtin ones), and
# `BusyLoadingError` is a `ConnectionError`; the OS errors are socket-level failures.
_OUTAGE_ERRORS: tuple[type[BaseException], ...] = (
    redis.ConnectionError,
    redis.TimeoutError,
    OSError,
)


class RedisBudget:
    """Redis time one request may spend over all its calls (T-B1-6). Before each call the gate
    checks `allows()`: when the time already spent plus the longest reply seen so far would pass
    the limit, the call is skipped (`RedisUnavailableError`, the breaker stays closed) and its
    caller degrades (limiters count in process, the cache is skipped). This is enforced, not
    only measured: a request pays at most the limit plus one reply."""

    def __init__(self, limit_ms: float) -> None:
        self.limit = limit_ms / 1000.0
        self.spent = 0.0
        self.longest = 0.0
        self.skipped = 0

    def allows(self) -> bool:
        return self.spent + self.longest <= self.limit

    def charge(self, seconds: float) -> None:
        self.spent += seconds
        self.longest = max(self.longest, seconds)


_budget: ContextVar[RedisBudget | None] = ContextVar("redis_budget", default=None)


def request_budget_spent() -> bool:
    """True when the current request has a Redis time budget and it would refuse the next call."""
    budget = _budget.get()
    return budget is not None and not budget.allows()


@contextmanager
def redis_time_budget(limit_ms: float) -> Iterator[RedisBudget]:
    """Bound the Redis time of everything the current request (thread) does inside the block.
    A limit of 0 or less means no budget. Code that runs after the response (background tasks)
    is outside the block and never budgeted."""
    budget = RedisBudget(limit_ms)
    token = _budget.set(budget if limit_ms > 0 else None)
    try:
        yield budget
    finally:
        _budget.reset(token)


def key_prefix() -> str:
    """Namespace of every key this app writes: `cc:{APP_ENV}:` (no user text, no secrets)."""
    return f"cc:{settings.app_env.lower()}:"


def _describe(url: str) -> str:
    """`host:port` of the Redis URL for log lines (never the password or path)."""
    try:
        parts = urlsplit(url)
        return f"{parts.hostname or '?'}:{parts.port or 6379}"
    except ValueError:
        return "redis"


class RedisGate:
    """Lazy, timeout-bounded, circuit-broken access to one Redis server."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._client: Any = None
        self._lock = threading.Lock()
        self._down_until = 0.0
        self._was_down = False
        self._last_warning = float("-inf")

    # ---- configuration ------------------------------------------------------------------
    @property
    def configured(self) -> bool:
        """True if REDIS_URL is set (or a client was injected, as tests do)."""
        return self._client is not None or bool(settings.redis_url.strip())

    @property
    def cooling_down(self) -> bool:
        """True while the circuit breaker is open: calls would be refused without trying."""
        return self._clock() < self._down_until

    def use_client(self, client: Any) -> None:
        """Use `client` instead of building one from REDIS_URL (tests; None = rebuild)."""
        with self._lock:
            self._client = client
            self._down_until = 0.0
            self._was_down = False

    def reset(self) -> None:
        """Drop the client and the breaker state (tests, or after changing REDIS_URL)."""
        self.use_client(None)
        self._last_warning = float("-inf")

    def _build(self) -> Any:
        return redis.Redis.from_url(
            settings.redis_url.strip(),
            socket_connect_timeout=settings.redis_timeout_seconds,
            socket_timeout=settings.redis_timeout_seconds,
            retry=Retry(NoBackoff(), 0),  # fail at once; the circuit breaker does the pacing
            decode_responses=True,
            health_check_interval=0,
        )

    # ---- calls ---------------------------------------------------------------------------
    def call(self, fn: Callable[[Any], T]) -> T:
        """Run `fn(client)`; raise `RedisUnavailableError` for any problem (never anything else)."""
        if not self.configured:
            raise RedisUnavailableError("REDIS_URL is not set")
        now = self._clock()
        if now < self._down_until:
            raise RedisUnavailableError("Redis is in its cooldown after an error")
        budget = _budget.get()
        if budget is not None and not budget.allows():
            budget.skipped += 1
            raise RedisUnavailableError("the request's Redis time budget is spent")
        started = self._clock()
        try:
            with self._lock:
                if self._client is None:
                    self._client = self._build()
                client = self._client
            result = fn(client)
        except _OUTAGE_ERRORS as exc:
            self._record_failure(exc)
            raise RedisUnavailableError(type(exc).__name__) from None
        except Exception as exc:  # noqa: BLE001 - a Redis problem must never reach a user
            raise RedisDataError(type(exc).__name__) from None
        finally:
            if budget is not None:
                budget.charge(self._clock() - started)
        self._record_success()
        return result

    def trip(self) -> None:
        """Open the breaker without an error: the caller found Redis too slow to use."""
        self._record_failure(TooSlowError())

    def _record_failure(self, exc: Exception) -> None:
        now = self._clock()
        self._down_until = now + settings.redis_cooldown_seconds
        self._was_down = True
        if now - self._last_warning >= _WARN_EVERY_SECONDS:
            self._last_warning = now
            log.warning(
                "Redis at %s is unavailable (%s); the query cache is skipped and rate limits "
                "are counted in this process until it is back",
                _describe(settings.redis_url), type(exc).__name__,
            )

    def _record_success(self) -> None:
        if self._was_down:
            self._was_down = False
            log.info("Redis at %s is reachable again", _describe(settings.redis_url))

    # ---- state ---------------------------------------------------------------------------
    def status(self) -> str:
        """`"disabled"` (no REDIS_URL), `"up"` (PING answered) or `"down"`."""
        if not self.configured:
            return "disabled"
        try:
            self.call(lambda c: c.ping())
        except RedisUnavailableError:
            return "down"
        return "up"


redis_gate = RedisGate()
