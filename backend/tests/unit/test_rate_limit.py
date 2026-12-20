"""Unit tests for the sliding-window rate limiter."""
import pytest

from app.core.rate_limit import SlidingWindowLimiter

pytestmark = pytest.mark.unit


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_limit_then_blocks():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(3, 60, clock=clock)
    assert [limiter.hit("u") for _ in range(3)] == [None, None, None]
    assert limiter.hit("u") == pytest.approx(60)


def test_window_slides():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(2, 60, clock=clock)
    limiter.hit("u")
    clock.now += 30
    limiter.hit("u")
    clock.now += 20
    assert limiter.hit("u") == pytest.approx(10)  # oldest hit expires in 10 s
    clock.now += 10
    assert limiter.hit("u") is None


def test_keys_are_independent():
    limiter = SlidingWindowLimiter(1, 60, clock=FakeClock())
    assert limiter.hit("alice") is None
    assert limiter.hit("bob") is None
    assert limiter.hit("alice") is not None


def test_rejected_hits_are_not_counted():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(1, 60, clock=clock)
    limiter.hit("u")
    for _ in range(5):
        limiter.hit("u")
    clock.now += 60
    assert limiter.hit("u") is None


def test_zero_limit_disables():
    limiter = SlidingWindowLimiter(0, 60)
    assert all(limiter.hit("u") is None for _ in range(100))


def test_check_does_not_record_and_clear_forgets():
    now = [0.0]
    lim = SlidingWindowLimiter(2, 60, clock=lambda: now[0])
    assert lim.check("k") is None
    assert lim.hit("k") is None and lim.hit("k") is None
    wait = lim.check("k")
    assert wait is not None and wait > 0
    lim.clear("k")
    assert lim.check("k") is None


def test_check_with_limit_zero_is_off():
    lim = SlidingWindowLimiter(0, 60)
    lim.hit("k")
    assert lim.check("k") is None
