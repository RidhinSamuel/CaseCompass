"""D8 / T-A3-14: global fair share of the PDF reader (max-min over reader time, express preemption).

The reader child is a short Python command, so no PDF, database or server is needed. Times are
scaled down (express box 1 s, quantum 0.2 s, queue wait 1.5 s).
"""
import asyncio
import contextvars
import json
import sys
import time

import pytest

from app.core.config import settings
from app.core.redis_client import redis_gate
from app.services import pdf_fairshare, pdf_isolation
from app.services.pdf_extract import PdfExtractionError
from tests.redis_support import DeadRedis, fake_client

pytestmark = pytest.mark.unit

ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
SLOW = [sys.executable, "-c", f"import time; time.sleep(3); print({ANSWER!r})"]
FAST = [sys.executable, "-c", f"print({ANSWER!r})"]


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    for table in (pdf_isolation._recent, pdf_isolation._recent_ip, pdf_isolation._shared_seen,
                  pdf_isolation._per_user, pdf_isolation._per_ip):
        table.clear()
    for key, value in dict(pdf_extract_max_parallel=2, pdf_extract_reserved_slots=1,
                           pdf_extract_max_per_user=1, pdf_extract_max_per_ip=1,
                           pdf_extract_express_seconds=1.0, pdf_extract_quantum_seconds=0.2,
                           pdf_extract_queue_wait_seconds=1.5,
                           pdf_extract_timeout_seconds=10).items():
        monkeypatch.setattr(settings, key, value)
    yield
    redis_gate.reset()


# --- the pure rules ----------------------------------------------------------------------

def test_waiters_are_ordered_by_least_usage_then_least_recently_served_then_first_come():
    keys = [pdf_fairshare.order_key(5.0, 0.0, 1.0), pdf_fairshare.order_key(0.0, 9.0, 3.0),
            pdf_fairshare.order_key(0.0, 2.0, 4.0), pdf_fairshare.order_key(0.0, 2.0, 2.0)]
    assert sorted(keys) == [keys[3], keys[2], keys[1], keys[0]]


def test_a_run_is_preempted_only_after_its_quantum_and_only_for_a_waiter_with_less_usage():
    f = pdf_fairshare.should_preempt
    assert not f(0.1, 3.0, [0.0], quantum=0.2)       # still inside its quantum
    assert not f(0.5, 3.0, [], quantum=0.2)          # nobody waits: keep the lane
    assert not f(0.5, 3.0, [3.0, 9.0], quantum=0.2)  # the waiters used as much or more
    assert f(0.5, 3.0, [9.0, 2.9], quantum=0.2)


# --- the allocator -----------------------------------------------------------------------

def test_a_free_slot_goes_to_the_waiter_that_used_least_reader_time(monkeypatch):
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 1)
    monkeypatch.setattr(settings, "pdf_extract_reserved_slots", 0)
    monkeypatch.setattr(settings, "pdf_extract_queue_wait_seconds", 5)
    monkeypatch.setattr(settings, "pdf_extract_max_per_ip", 5)
    quick = [sys.executable, "-c", f"import time; time.sleep(0.3); print({ANSWER!r})"]
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: quick)
    order = []

    async def parse(user):
        await pdf_isolation.extract_pdf_text_isolated(b"x", user_id=user)
        order.append(user)

    async def scenario():
        now = time.monotonic()
        pdf_isolation._charge("heavy", 40.0)  # used 40 s of the last minute
        pdf_isolation._charge("light", 1.0)
        assert pdf_isolation._used_seconds("light", now) < pdf_isolation._used_seconds("heavy", now)
        first = asyncio.ensure_future(parse("holder"))
        await asyncio.sleep(0.1)
        heavy = asyncio.ensure_future(parse("heavy"))  # asks first ...
        await asyncio.sleep(0.05)
        light = asyncio.ensure_future(parse("light"))  # ... but has used much less
        await asyncio.gather(first, heavy, light)

    asyncio.run(scenario())
    assert order == ["holder", "light", "heavy"]


def test_no_starvation_with_sixteen_flooding_addresses(monkeypatch):
    """16 attackers on 16 addresses keep slow parses running back to back; a victim on its own
    address uploads a quick PDF every 0.3 s. Every upload of the victim must be answered `ok`
    within the queue wait (a turn, not a refusal), at least 80% of them."""
    is_victim = contextvars.ContextVar("is_victim", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: FAST if is_victim.get() else SLOW)

    async def scenario():
        end = time.monotonic() + 8.0

        async def hog(n):
            while time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id=f"att{n}", client_ip=f"198.51.100.{n}")
                except Exception:  # noqa: BLE001 - a refusal just means "try again"
                    await asyncio.sleep(0.05)

        async def victim():
            results = []
            is_victim.set(True)
            await asyncio.sleep(0.5)
            while time.monotonic() < end - 1.5:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id="victim", client_ip="192.0.2.1")
                    results.append("ok")
                except pdf_isolation.PdfReaderBusyError as exc:
                    results.append(exc.status_code)
                await asyncio.sleep(0.3)
            return results

        *_, got = await asyncio.gather(*[hog(n) for n in range(1, 17)], victim())
        return got

    got = asyncio.run(scenario())
    assert len(got) >= 3 and got.count("ok") * 10 >= len(got) * 8, got


def test_an_express_parse_is_preempted_after_its_quantum_when_a_lighter_client_waits(monkeypatch):
    """Without a waiter the slow parse keeps the lane up to the box; with one it is stopped after
    the quantum, the lane changes hands, and the waiter is served."""
    is_victim = contextvars.ContextVar("is_victim", default=False)
    monkeypatch.setattr(settings, "pdf_extract_express_seconds", 2.0)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: FAST if is_victim.get() else SLOW)

    async def scenario():
        holder = asyncio.ensure_future(  # takes the general slot
            pdf_isolation.extract_pdf_text_isolated(b"x", user_id="g", client_ip="198.51.100.9"))
        await asyncio.sleep(0.2)
        t0 = time.monotonic()
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as alone:  # express, nobody waits
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a", client_ip="198.51.100.1")
        alone_took = time.monotonic() - t0
        pdf_isolation._recent.clear()
        pdf_isolation._recent_ip.clear()

        async def attacker():
            with pytest.raises(pdf_isolation.PdfReaderBusyError) as exc:
                await pdf_isolation.extract_pdf_text_isolated(
                    b"x", user_id="a", client_ip="198.51.100.1")
            return exc.value, time.monotonic() - t1

        t1 = time.monotonic()
        att = asyncio.ensure_future(attacker())
        await asyncio.sleep(0.4)
        is_victim.set(True)
        t2 = time.monotonic()
        out = await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="v", client_ip="192.0.2.1")
        victim_wait = time.monotonic() - t2
        err, att_took = await att
        holder.cancel()
        await asyncio.gather(holder, return_exceptions=True)
        return alone.value, alone_took, out[0], victim_wait, err, att_took

    alone, alone_took, text, victim_wait, err, att_took = asyncio.run(scenario())
    assert alone.status_code == 503 and 1.8 < alone_took < 3.0  # full 2 s box, not preempted
    assert text == "ok" and victim_wait < 1.0                  # about the quantum plus start-up
    assert err.status_code == 503 and "more than its turn" in err.message and att_took < 1.5


# --- refill, shared state, fallback, outage ----------------------------------------------

def test_usage_refills_when_the_window_ends(monkeypatch):
    pdf_isolation._charge("a", 30.0, "203.0.113.1")
    now = time.monotonic()
    assert pdf_isolation._used_seconds("a", now, "203.0.113.1") == 30.0
    later = now + pdf_isolation.FAIR_WINDOW_SECONDS + 1
    assert pdf_isolation._used_seconds("a", later, "203.0.113.1") == 0.0


def test_the_order_uses_usage_shared_through_redis_and_never_forgets_it_when_redis_dies():
    redis_gate.use_client(fake_client())

    async def scenario():
        await pdf_isolation._store_shared("heavy", "203.0.113.1", 30.0)  # another process charged it
        await pdf_isolation._load_shared("heavy", "203.0.113.1")
        seen = pdf_isolation._used_seconds("heavy", time.monotonic(), "203.0.113.1")
        redis_gate.use_client(DeadRedis())  # Redis goes down: the cached figure stays (fails safe)
        await pdf_isolation._load_shared("heavy", "203.0.113.1")
        kept = pdf_isolation._used_seconds("heavy", time.monotonic(), "203.0.113.1")
        return seen, kept

    seen, kept = asyncio.run(scenario())
    assert seen == 30.0 and kept == 30.0


def test_without_redis_the_in_process_counts_still_order_and_preempt(monkeypatch):
    redis_gate.use_client(DeadRedis())
    monkeypatch.setattr(settings, "pdf_extract_queue_wait_seconds", 1.5)
    is_victim = contextvars.ContextVar("is_victim", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: FAST if is_victim.get() else SLOW)

    async def scenario():
        end = time.monotonic() + 5.0

        async def hog(n):
            while time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id=f"att{n}", client_ip=f"198.51.100.{n}")
                except Exception:  # noqa: BLE001
                    await asyncio.sleep(0.05)

        async def victim():
            results = []
            is_victim.set(True)
            await asyncio.sleep(0.5)
            while time.monotonic() < end - 1.5:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id="victim", client_ip="192.0.2.1")
                    results.append("ok")
                except pdf_isolation.PdfReaderBusyError as exc:
                    results.append(exc.status_code)
                await asyncio.sleep(0.3)
            return results

        *_, got = await asyncio.gather(*[hog(n) for n in range(1, 9)], victim())
        return got

    got = asyncio.run(scenario())
    assert len(got) >= 2 and got.count("ok") * 10 >= len(got) * 8, got


def test_redis_outage_fails_safe_the_caps_stay_in_force(monkeypatch):
    """A dead Redis must not switch the limits off: the per-user and per-IP caps still answer
    429, a slow parse is still stopped at the box, and nothing raises."""
    redis_gate.use_client(DeadRedis())
    monkeypatch.setattr(settings, "pdf_extract_timeout_seconds", 1.0)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLOW)

    async def scenario():
        first = asyncio.ensure_future(
            pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a", client_ip="198.51.100.1"))
        await asyncio.sleep(0.3)
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as same_user:
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a", client_ip="198.51.100.2")
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as same_ip:
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="b", client_ip="198.51.100.1")
        with pytest.raises(PdfExtractionError):  # the 1 s time box still kills the slow reader
            await first
        return same_user.value, same_ip.value

    same_user, same_ip = asyncio.run(scenario())
    assert same_user.status_code == 429 and same_ip.status_code == 429
    assert pdf_isolation._per_user == {} and pdf_isolation._per_ip == {}


# --- T-D8-2, T-D8-3 (tester fixes) --------------------------------------------------------

def test_a_run_that_reads_pages_keeps_its_turn_within_the_grace_a_stuck_one_does_not():
    f = pdf_fairshare.should_preempt
    assert f(2.0, 2.5, [0.0], quantum=1.0)                    # stuck: preempted
    assert not f(2.0, 2.5, [0.0], quantum=1.0, grace=4.0)     # reading pages, 2.5 < 4: keeps it
    assert f(5.0, 5.5, [0.0], quantum=1.0, grace=4.0)         # grace used up
    assert not f(2.0, 7.0, [3.5], quantum=1.0, grace=4.0)     # waiter has used 3.5, runner 7 - 4 = 3


def test_the_reader_child_reports_one_progress_line_per_page_before_the_result():
    import subprocess

    import fitz

    doc = fitz.open()
    for _ in range(3):
        doc.new_page().insert_text((72, 72), "some text on the page")
    data = doc.tobytes()
    out = subprocess.run(
        pdf_isolation.worker_command(), input=data, capture_output=True, timeout=60, check=True
    ).stdout
    assert out.count(b"P\n") == 3
    assert json.loads(out.strip().splitlines()[-1])["report"]["page_count"] == 3


def test_a_full_queue_pushes_out_the_waiter_that_used_most_and_refuses_a_heavier_newcomer(monkeypatch):
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 1)
    monkeypatch.setattr(settings, "pdf_extract_reserved_slots", 0)
    monkeypatch.setattr(settings, "pdf_extract_max_waiting", 2)
    monkeypatch.setattr(settings, "pdf_extract_queue_wait_seconds", 5)
    monkeypatch.setattr(settings, "pdf_extract_max_per_ip", 9)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLOW)

    async def parse(user):
        try:
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id=user)
        except pdf_isolation.PdfReaderBusyError as exc:
            return exc.status_code, exc.message
        return "ok"

    async def scenario():
        pdf_isolation._charge("heavy", 30.0)
        pdf_isolation._charge("medium", 10.0)
        pdf_isolation._charge("light", 1.0)
        holder = asyncio.ensure_future(parse("holder"))
        await asyncio.sleep(0.2)
        heavy = asyncio.ensure_future(parse("heavy"))
        medium = asyncio.ensure_future(parse("medium"))
        await asyncio.sleep(0.2)
        light = asyncio.ensure_future(parse("light"))       # queue full: pushes `heavy` out
        await asyncio.sleep(0.2)
        pdf_isolation._charge("worse", 99.0)
        worse = await parse("worse")                         # heavier than everybody: refused
        pushed = await asyncio.wait_for(heavy, 2)
        for task in (holder, medium, light):
            task.cancel()
        await asyncio.gather(holder, medium, light, return_exceptions=True)
        return pushed, worse

    pushed, worse = asyncio.run(scenario())
    assert pushed[0] == 503 and worse[0] == 503 and "queue is full" in worse[1]


def _feed(prog, clock, pages, gap, total):
    """Deliver `pages` more pages to `prog`, one every `gap` seconds, like the reader's pipe does."""
    for _ in range(pages):
        clock[0] += gap
        prog.note(f"N {total}\n".encode() + b"P\n" * (prog.pages + 1))


def test_progress_grace_needs_a_file_that_finishes_inside_the_express_box_at_its_recent_pace(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(pdf_isolation.time, "monotonic", lambda: clock[0])
    gap = 0.125  # the stall limit the run loop passes: quantum / 2
    honest = pdf_isolation._Progress()
    _feed(honest, clock, 2, 0.02, 100)
    assert not honest.finishes_within(0.5, 8.0, gap)         # 2 pages done: no verdict yet
    _feed(honest, clock, 28, 0.02, 100)                      # 50 pages/s: the rest takes 1.4 s
    assert honest.finishes_within(1.0, 8.0, gap)             # honest 100-page file
    many = pdf_isolation._Progress()
    _feed(many, clock, 30, 0.03, 400)                        # 33 pages/s, 400 pages: 12 s in all
    assert not many.finishes_within(1.0, 8.0, gap)           # many cheap pages: no grace (T-R3-6)
    unknown = pdf_isolation._Progress()
    unknown.note(b"P\n" * 10)                                # page count never announced
    assert not unknown.finishes_within(1.0, 8.0, gap)


def test_a_file_that_starts_cheap_and_then_slows_down_loses_the_grace(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(pdf_isolation.time, "monotonic", lambda: clock[0])
    gap = 0.125
    prog = pdf_isolation._Progress()
    _feed(prog, clock, 3, 0.0, 12)                            # 3 instant pages (T-R4-6)
    assert prog.finishes_within(0.1, 8.0, gap)               # looks fine so far
    clock[0] += 0.2                                          # no page for longer than the gap
    assert not prog.finishes_within(0.3, 8.0, gap)           # a stall drops it at once
    _feed(prog, clock, 2, 1.7, 12)                            # slow pages: recent pace 1.7 s/page
    assert not prog.finishes_within(3.7, 8.0, gap)
    paced = pdf_isolation._Progress()
    _feed(paced, clock, 3, 0.0, 300)
    _feed(paced, clock, 6, 0.1, 300)                         # 10 pages/s, 300 pages: 30 s
    assert not paced.finishes_within(0.7, 8.0, gap)


def test_the_page_count_line_is_found_after_a_notice_the_library_printed():
    prog = pdf_isolation._Progress()
    prog.note(b"MuPDF warning: something\nN 100\nP\n")
    assert prog.total == 100 and prog.pages == 1
