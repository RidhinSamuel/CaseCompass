"""D4: the one-round-trip search limits and the per-request Redis time budget (T-B1-6, T-B1-11)."""
import pytest

from app.core.rate_limit import SlidingWindowLimiter, hit_all
from app.core.redis_client import RedisGate, redis_time_budget
from tests.redis_support import DeadRedis, fake_client, gate_with
from tests.unit.test_b1_fixes import Counting

pytestmark = pytest.mark.unit


def _limiters(gate, minute=2, day=5):
    return [SlidingWindowLimiter(minute, 60, name="m", gate=gate),
            SlidingWindowLimiter(day, 86400, name="d", gate=gate)]


def test_two_search_limits_are_one_round_trip():
    client = Counting(fake_client())
    gate = gate_with(client)
    assert hit_all(_limiters(gate), "u") is None
    # the fake counts register_script (no network in real redis-py) as well as the call
    assert client.trips <= 2


def test_a_refusal_names_the_limit_and_records_nothing_on_the_others():
    gate = gate_with(fake_client())
    lims = _limiters(gate, minute=1, day=5)
    assert hit_all(lims, "u") is None
    refused = hit_all(lims, "u")
    assert refused is not None and refused[0] == 0 and refused[1] > 0
    day_key = lims[1]._redis_key("u")
    assert gate.call(lambda c: c.zcard(day_key)) == 1  # the refused hit did not count for "day"


def test_a_disabled_limit_is_skipped_and_all_disabled_means_allowed():
    gate = gate_with(fake_client())
    lims = _limiters(gate, minute=0, day=1)
    assert hit_all(lims, "u") is None
    assert hit_all(lims, "u")[0] == 1
    assert hit_all(_limiters(gate, 0, 0), "u") is None


def test_with_redis_down_each_limit_counts_in_process():
    gate = gate_with(DeadRedis())
    lims = _limiters(gate, minute=1, day=5)
    assert hit_all(lims, "u") is None
    assert hit_all(lims, "u")[0] == 0


def test_the_budget_skips_calls_once_spent_and_leaves_the_breaker_closed():
    client = Counting(fake_client(), delay=0.06)
    gate: RedisGate = gate_with(client)
    with redis_time_budget(150) as budget:
        gate.call(lambda c: c.get("a"))  # 60 ms
        gate.call(lambda c: c.get("a"))  # 120 ms
        with pytest.raises(Exception, match="budget"):  # 120 + 60 would pass 150
            gate.call(lambda c: c.get("a"))
    assert budget.skipped == 1 and client.trips == 2
    assert gate.cooling_down is False
    gate.call(lambda c: c.get("a"))  # outside the block there is no budget


def test_no_budget_means_no_limit():
    gate = gate_with(Counting(fake_client(), delay=0.01))
    with redis_time_budget(0):
        for _ in range(5):
            gate.call(lambda c: c.get("a"))


def test_inflight_counter_counts_running_attempts_in_process_and_through_redis():
    from app.core.keyed_lock import InflightCounter

    gate = gate_with(fake_client())
    a, b = InflightCounter("t", gate=gate), InflightCounter("t", gate=gate)  # two "processes"
    with a.running("ip") as n1, b.running("ip") as n2:
        assert (n1, n2) == (1, 2)
    with a.running("ip") as n3:
        assert n3 == 1  # both left
    dead = InflightCounter("t", gate=gate_with(DeadRedis()))
    with dead.running("ip") as n4, dead.running("ip") as n5:
        assert (n4, n5) == (1, 2)


def test_limiter_count_follows_the_window():
    gate = gate_with(fake_client())
    lim = SlidingWindowLimiter(5, 60, name="c", gate=gate)
    lim.hit("k")
    lim.hit("k")
    assert lim.count("k") == 2 and lim.count("other") == 0
    local = SlidingWindowLimiter(5, 60)
    local.hit("k")
    assert local.count("k") == 1
