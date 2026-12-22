"""Fast, database-free tests for the two A5 fixes (T-A5-1 limiter reservation, T-A5-2 file names)."""
import threading

import pytest

from app.api.routes.documents import clean_filename
from app.core.rate_limit import SlidingWindowLimiter

pytestmark = pytest.mark.security


@pytest.mark.parametrize("raw,expected", [
    ("report.pdf", "report.pdf"),
    ("../../etc/passwd.pdf", "passwd.pdf"),
    ("..\\..\\windows\\evil.pdf", "evil.pdf"),
    ("/abs/path/x.pdf", "x.pdf"),
    ("a\x00b.pdf", "ab.pdf"),
    ("line\nbreak\r\n.pdf", "linebreak.pdf"),
    ("ünïcödé-案件.pdf", "ünïcödé-案件.pdf"),
    ("", ""),
    (None, ""),
    ("dir/", ""),
])
def test_clean_filename(raw, expected):
    assert clean_filename(raw) == expected


def test_reserve_is_atomic_under_threads():
    lim = SlidingWindowLimiter(5, 60)
    results = []
    barrier = threading.Barrier(20)

    def go():
        barrier.wait()
        results.append(lim.reserve("k")[0])

    threads = [threading.Thread(target=go) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(None) == 5 and len(results) == 20


def test_release_gives_back_only_that_hit():
    lim = SlidingWindowLimiter(2, 60)
    _, first = lim.reserve("k")
    _, second = lim.reserve("k")
    assert lim.reserve("k")[0] is not None  # full
    lim.release("k", first)
    assert lim.reserve("k")[0] is None  # one slot is back
    assert lim.reserve("k")[0] is not None
    lim.release("k", None)  # nothing to release
    lim.release("k", "no-such-ticket")
    assert lim.reserve("k")[0] is not None
    assert second is not None


def test_limit_zero_reserves_nothing():
    assert SlidingWindowLimiter(0, 60).reserve("k") == (None, None)
