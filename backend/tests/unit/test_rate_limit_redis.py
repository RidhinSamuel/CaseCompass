"""CC-063: rate limits counted in Redis, shared between processes, with in-process fallback.

The first block runs the existing limiter contract (tests/unit/test_rate_limit.py) against
both backends. The rest covers sharing, hashed keys and the Redis-outage behaviour.
"""
import time

import pytest

from app.core.rate_limit import SlidingWindowLimiter
from tests.redis_support import DeadRedis, fake_client, gate_with

pytestmark = pytest.mark.unit

WINDOW = 0.4  # seconds; the Redis side uses the server clock, so the tests really wait


class Backend:
    def __init__(self, kind):
        self.kind = kind
        self.now = 1000.0
        self.client = fake_client()

    def make(self, limit, window=WINDOW, name="t"):
        if self.kind == "memory":
            return SlidingWindowLimiter(limit, window, clock=lambda: self.now)
        return SlidingWindowLimiter(limit, window, name=name, gate=gate_with(self.client))

    def advance(self, seconds):
        if self.kind == "memory":
            self.now += seconds
        else:
            time.sleep(seconds)


@pytest.fixture(params=["memory", "redis"])
def backend(request):
    return Backend(request.param)


def test_allows_up_to_limit_then_blocks(backend):
    limiter = backend.make(3)
    assert [limiter.hit("u") for _ in range(3)] == [None, None, None]
    wait = limiter.hit("u")
    assert wait is not None and 0 < wait <= WINDOW


def test_window_slides(backend):
    limiter = backend.make(2)
    limiter.hit("u")
    backend.advance(WINDOW / 2)
    limiter.hit("u")
    assert limiter.hit("u") is not None  # both still inside the window
    backend.advance(WINDOW / 2 + 0.05)  # the first hit has left the window, the second has not
    assert limiter.hit("u") is None
    assert limiter.hit("u") is not None


def test_keys_are_independent(backend):
    limiter = backend.make(1)
    assert limiter.hit("alice") is None
    assert limiter.hit("bob") is None
    assert limiter.hit("alice") is not None


def test_rejected_hits_are_not_counted(backend):
    limiter = backend.make(1)
    limiter.hit("u")
    for _ in range(5):
        limiter.hit("u")
    backend.advance(WINDOW + 0.05)
    assert limiter.hit("u") is None


def test_zero_limit_disables(backend):
    limiter = backend.make(0)
    assert all(limiter.hit("u") is None for _ in range(50))
    assert limiter.check("u") is None


def test_check_does_not_record_and_clear_forgets(backend):
    limiter = backend.make(2)
    assert limiter.check("k") is None
    assert limiter.hit("k") is None and limiter.hit("k") is None
    wait = limiter.check("k")
    assert wait is not None and wait > 0
    limiter.clear("k")
    assert limiter.check("k") is None
    assert limiter.hit("k") is None


def test_check_never_adds_hits(backend):
    limiter = backend.make(1)
    for _ in range(10):
        assert limiter.check("k") is None
    assert limiter.hit("k") is None


def test_reset_forgets_everything(backend):
    limiter = backend.make(1)
    limiter.hit("a")
    limiter.hit("b")
    limiter.reset()
    assert limiter.hit("a") is None and limiter.hit("b") is None


def test_limit_can_be_changed_at_run_time(backend):
    limiter = backend.make(5)
    limiter.limit = 1
    assert limiter.hit("u") is None
    assert limiter.hit("u") is not None


# ---- sharing -------------------------------------------------------------------------------


def test_two_limiters_on_one_redis_enforce_one_combined_limit():
    client = fake_client()
    a = SlidingWindowLimiter(3, 60, name="search", gate=gate_with(client))
    b = SlidingWindowLimiter(3, 60, name="search", gate=gate_with(client))  # another process
    results = [a.hit("u"), b.hit("u"), a.hit("u"), b.hit("u"), a.hit("u")]
    assert results[:3] == [None, None, None]
    assert results[3] is not None and results[4] is not None


def test_limiters_with_different_names_do_not_share():
    client = fake_client()
    minute = SlidingWindowLimiter(1, 60, name="search-minute", gate=gate_with(client))
    day = SlidingWindowLimiter(1, 60, name="search-day", gate=gate_with(client))
    assert minute.hit("u") is None and day.hit("u") is None


def test_clear_in_one_process_frees_the_key_for_all():
    client = fake_client()
    a = SlidingWindowLimiter(1, 60, name="login", gate=gate_with(client))
    b = SlidingWindowLimiter(1, 60, name="login", gate=gate_with(client))
    a.hit("u")
    assert b.hit("u") is not None
    a.clear("u")
    assert b.hit("u") is None


def test_redis_keys_are_hashed_and_expire():
    client = fake_client()
    limiter = SlidingWindowLimiter(2, 30, name="login-email", gate=gate_with(client))
    limiter.hit("victim@example.com")
    (key,) = client.keys("*")
    assert "victim" not in key and "example.com" not in key
    assert key.startswith("cc:") and ":rl:login-email:" in key
    assert 0 < client.pttl(key) <= 30_000
    assert client.zcard(key) == 1


def test_stored_hits_stay_bounded_by_the_limit_even_under_attack():
    client = fake_client()
    limiter = SlidingWindowLimiter(3, 60, name="x", gate=gate_with(client))
    for _ in range(200):
        limiter.hit("u")
    (key,) = client.keys("*")
    assert client.zcard(key) == 3


def test_the_server_clock_decides_not_the_callers():
    """A limiter built with a (wrong) local clock still uses Redis time when it has a name."""
    client = fake_client()
    skewed = SlidingWindowLimiter(1, 60, clock=lambda: 0.0, name="x", gate=gate_with(client))
    other = SlidingWindowLimiter(1, 60, clock=lambda: 10_000.0, name="x", gate=gate_with(client))
    assert skewed.hit("u") is None
    assert other.hit("u") is not None


# ---- Redis outage --------------------------------------------------------------------------


def test_outage_falls_back_to_in_process_counting_and_still_limits():
    clock = [0.0]
    limiter = SlidingWindowLimiter(
        2, 60, clock=lambda: clock[0], name="x", gate=gate_with(DeadRedis())
    )
    assert limiter.hit("u") is None and limiter.hit("u") is None
    assert limiter.hit("u") == pytest.approx(60)  # NOT unlimited
    assert limiter.check("u") == pytest.approx(60)
    limiter.clear("u")
    limiter.reset()
    assert limiter.hit("u") is None


def test_redis_dying_mid_run_switches_to_process_counts_without_an_error():
    client = fake_client()
    gate = gate_with(client)
    limiter = SlidingWindowLimiter(2, 60, name="x", gate=gate)
    assert limiter.hit("u") is None
    gate.use_client(DeadRedis())
    assert limiter.hit("u") is None  # counted in process now; the hit made while Redis was up
    assert limiter.hit("u") is not None  # is mirrored in memory, so the limit of 2 holds (D7)


def test_recovery_goes_back_to_the_shared_counters_and_keeps_the_hits_counted_meanwhile():
    """D7: a hit counted in memory while Redis was skipped still counts after Redis is back (it
    used to be forgotten, so the window allowed up to 2 x limit hits)."""
    client = fake_client()
    gate = gate_with(client)
    clock = [0.0]
    limiter = SlidingWindowLimiter(1, 60, clock=lambda: clock[0], name="x", gate=gate)
    gate.use_client(DeadRedis())
    assert limiter.hit("u") is None  # counted in process
    gate.use_client(client)  # Redis is back
    assert limiter.hit("u") is not None  # the in-process hit is still inside the window
    clock[0] = 61.0  # the window has passed
    assert limiter.hit("u") is None  # now counted in the shared counter
    assert limiter.hit("u") is not None


def test_a_limiter_without_a_name_never_touches_redis():
    dead = DeadRedis()
    limiter = SlidingWindowLimiter(1, 60, gate=gate_with(dead))
    limiter.hit("u")
    limiter.check("u")
    limiter.clear("u")
    limiter.reset()
    assert dead.calls == 0


def test_without_redis_configured_named_limiters_are_in_process():
    clock = [0.0]
    limiter = SlidingWindowLimiter(1, 60, clock=lambda: clock[0], name="x", gate=gate_with(None))
    assert limiter.hit("u") is None
    assert limiter.hit("u") is not None


def test_outage_after_a_full_bucket_allows_at_most_processes_times_limit():
    """D7 / T-D7-8: two processes share Redis; once Redis is gone each counts its own mirrored
    hits, so the window sees at most 2 x limit (it was (processes + 1) x limit)."""
    client = fake_client()
    gates = [gate_with(client), gate_with(client)]
    limiters = [SlidingWindowLimiter(40, 60, name="x", gate=g) for g in gates]
    allowed = 0
    for i in range(80):  # the bucket fills up through both processes
        allowed += limiters[i % 2].hit("u") is None
    assert allowed == 40
    for g in gates:
        g.use_client(DeadRedis())
    for _ in range(100):
        for lim in limiters:
            allowed += lim.hit("u") is None
    assert allowed == 80  # 2 x limit, never 3 x
