"""D8 tester (independent): confirmed defects, as strict xfail tests. Row numbers refer to
docs/REQUIREMENTS.md (T-D8-n). When a defect is fixed, remove the marker.
"""
import threading

import pytest

from app.core.rate_limit import SlidingWindowLimiter
from app.core.redis_client import RedisUnavailableError
from tests.redis_support import fake_client, gate_with

pytestmark = pytest.mark.unit


# --- T-D8-1: the shared limiter can let more than `limit` hits through when Redis is slow ------
# `SlidingWindowLimiter._shared` reads the hits this process counted (`_local_active`) BEFORE the
# Redis round trip and Redis never sees hits that other threads count in process while the breaker
# is open. A thread whose Redis call is in flight when the breaker trips for the others therefore
# works from a stale "mine = 0", and Redis (which holds none of the in-process hits) allows it.
# The global LLM cap (`rag.llm_limiter`, which the D4 change exempted from the request's Redis
# budget) is such a limiter: `tests/security/test_rate_limits.py::
# test_global_llm_cap_holds_under_parallel_burst_across_users` saw 8 provider calls for a cap of 6.
def test_in_flight_redis_call_cannot_push_the_limiter_over_its_limit():
    gate = gate_with(fake_client())
    real_call = gate.call
    in_flight = threading.Event()
    release = threading.Event()

    def call(fn):
        if threading.current_thread().name == "slow-redis-caller":
            in_flight.set()  # the snapshot of this process's hits has been taken
            assert release.wait(10)
            return real_call(fn)
        raise RedisUnavailableError("breaker open")  # what the others see: count in process

    gate.call = call  # type: ignore[method-assign]
    limiter = SlidingWindowLimiter(2, 60, name="t", gate=gate)
    allowed: list[bool] = []
    slow = threading.Thread(
        target=lambda: allowed.append(limiter.hit("k") is None), name="slow-redis-caller"
    )
    slow.start()
    assert in_flight.wait(10)
    allowed += [limiter.hit("k") is None for _ in range(2)]  # the cap (2) is reached in process
    assert allowed == [True, True]
    release.set()
    slow.join(10)
    assert sum(allowed) <= 2, f"limit 2 let {sum(allowed)} hits through"


# --- T-D8-3: an honest PDF that needs more than one quantum is starved for as long as addresses flood
# The express lane stops every parse after `PDF_EXTRACT_QUANTUM_SECONDS` when a waiter with less
# usage is queued, and the usage of the stopped run is charged to its owner, so the retry ranks even
# lower. The general slot is held by the flooders' long parses. A legitimate file that needs 0.6
# "seconds" (scaled; 3 s for a 100-page PDF in the real runs, box 8 s) never finishes while 16 addresses
# keep asking, however often it retries (real run: 17 tries over 150 s, all `503`).
import asyncio  # noqa: E402
import contextvars  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.redis_client import redis_gate  # noqa: E402
from app.services import pdf_isolation  # noqa: E402

_ANSWER = json.dumps({"text": "ok", "report": {"page_count": 100, "text_page_count": 100}})
_FLOOD = [sys.executable, "-c", f"import time; time.sleep(3); print({_ANSWER!r})"]
# A real reader child writes one "P" line per page it has read (T-D8-3: progress tells a file that is
# read page by page from one stuck inside a page); this stand-in does so every 0.1 s for 0.8 s.
_HONEST = [sys.executable, "-c",
           "import time\nprint('N 8', flush=True)\nfor _ in range(8):\n time.sleep(0.1); print('P', flush=True)\n"
           f"print({_ANSWER!r})"]


def test_an_honest_file_longer_than_one_quantum_eventually_gets_read_under_a_flood(monkeypatch):
    for table in (pdf_isolation._recent, pdf_isolation._recent_ip, pdf_isolation._shared_seen,
                  pdf_isolation._per_user, pdf_isolation._per_ip):
        table.clear()
    for key, value in dict(pdf_extract_max_parallel=2, pdf_extract_reserved_slots=1,
                           pdf_extract_max_per_user=1, pdf_extract_max_per_ip=1,
                           pdf_extract_express_seconds=2.0, pdf_extract_quantum_seconds=0.25,
                           pdf_extract_queue_wait_seconds=3.75, pdf_extract_timeout_seconds=10).items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(pdf_isolation, "FAIR_WINDOW_SECONDS", 15.0)  # 60 s window at 1/4 scale
    honest = contextvars.ContextVar("honest", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: _HONEST if honest.get() else _FLOOD)

    async def scenario():
        end = time.monotonic() + 20.0
        stop = asyncio.Event()

        async def hog(n):
            while not stop.is_set() and time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id=f"att{n}", client_ip=f"198.51.100.{n}")
                except Exception:  # noqa: BLE001 - a refusal just means "try again"
                    await asyncio.sleep(0.05)

        async def victim():
            honest.set(True)
            await asyncio.sleep(0.5)
            codes = []
            while time.monotonic() < end - 1.0:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id="honest", client_ip="192.0.2.1")
                    codes.append("ok")
                    break
                except pdf_isolation.PdfReaderBusyError as exc:
                    codes.append(exc.status_code)
                    await asyncio.sleep(0.3)  # the client's retry
            stop.set()
            return codes

        *_, codes = await asyncio.gather(*[hog(n) for n in range(1, 17)], victim())
        return codes

    try:
        codes = asyncio.run(scenario())
    finally:
        redis_gate.reset()
    assert "ok" in codes, f"never read in {len(codes)} tries: {codes}"
