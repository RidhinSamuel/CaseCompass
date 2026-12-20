"""In-process sliding-window rate limiting.

State lives in this process's memory, so each API process enforces its own
limits: with N processes the effective limit is up to N times the setting.
That is enough for a small deployment; move the counters to a shared store
(Postgres or Redis) before running many API replicas.
"""
import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    """Allow at most `limit` hits per `window_seconds` for each key.

    A limit of 0 (or less) disables the limiter.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> float | None:
        """Record a hit for `key`.

        Returns None when the hit is allowed, otherwise the number of seconds
        until the next hit would be allowed (the hit is then not recorded).
        """
        if self.limit <= 0:
            return None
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
        """Forget all hits for `key`."""
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
