"""Read a PDF in a child process that is killed if it overruns the time box (T-A3-1).

PyMuPDF holds the GIL inside single C calls (up to several seconds on a PDF whose content
stream inflates to hundreds of MB), so a thread (`asyncio.to_thread`) does not keep the event
loop free and cannot be stopped. Here the parse runs in `app.services.pdf_worker`, a separate
Python process: the API loop only waits on pipes, `PDF_EXTRACT_TIMEOUT_SECONDS` is a hard wall
clock limit that kills the process, and `PDF_EXTRACT_MEMORY_MB` caps its memory. Every failure
(timeout, crash, limit hit, bad output) becomes a `PdfExtractionError`, which the route answers
with `422`.

Fair sharing of the reader slots (T-A3-7), per API process:

* at most `PDF_EXTRACT_MAX_PARALLEL` children run at once;
* one user may hold at most `PDF_EXTRACT_MAX_PER_USER` of them (running or waiting): more is
  refused at once with `PdfReaderBusyError` (`429`);
* waiting for a free slot lasts at most `PDF_EXTRACT_QUEUE_WAIT_SECONDS`, then `PdfReaderBusyError`
  (`503`) with a retry hint, instead of queueing behind other users' 30 s time boxes;
* when the client hangs up (`is_disconnected`), the wait is dropped or the running child is
  killed (`PdfClientGoneError`), so abandoned uploads stop using a slot.

Fairness between clients (T-A3-11, T-A3-14, D8), per API process, with the reader time shared
through Redis when it is configured:

* one client IP may hold at most `PDF_EXTRACT_MAX_PER_IP` parses (running or waiting), however
  many accounts it registers (`429`);
* the last `PDF_EXTRACT_RESERVED_SLOTS` slots are an express lane: a parse there is stopped after
  `PDF_EXTRACT_EXPRESS_SECONDS` (`503`, retry);
* global fair share (max-min fairness over reader time, rules in `app.services.pdf_fairshare`):
  a client's usage is the reader time its account or its IP (the larger) used in the last 60 s.
  A free slot goes to the waiter with the LEAST usage (ties: served least recently, then first
  come), and a parse in the express lane that has run `PDF_EXTRACT_QUANTUM_SECONDS` is stopped
  (`503`, retry) when a waiter with less usage is queued. So a client that uses little waits about
  one quantum for the lane, however many addresses flood it, and a waiter is queued for up to
  `PDF_EXTRACT_QUEUE_WAIT_SECONDS` (it is delayed, not refused). Nobody waiting: the parse keeps
  the lane up to the box, so the lane is never idle while there is demand. Old versions closed
  the lane to a client that had used its allowance; that left it idle for the user of a busy
  minute and each new address got a fresh allowance, so it is gone;
* the usage is charged to the client IP as well as the account, so new accounts from one address
  share it. It is written to Redis (`cc:{env}:pdfr:...`, a 60 s window per key) and read at
  admission, so the API processes (`WEB_CONCURRENCY`) of one deployment share it; without Redis,
  or when it is slow or down, each process counts alone and a figure already read is kept (the
  caps and the order stay in force: Redis outage fails safe, not open);
* progress grace (T-D8-3, T-R3-6, T-R4-6): the reader child writes `N <page count>` and one `P`
  line per page. At every check (each 0.25 s) a parse may stay up to
  `PDF_EXTRACT_EXPRESS_SECONDS / 2` ahead of the lightest waiter only if `_Progress.finishes_within`
  holds: the page count is known, at least 3 pages are done, no page is overdue by more than half
  a quantum (a stall drops the grace at once), and the time per page over the LAST 6 pages times
  the pages still to read fits in the express box together with the time already spent. A
  parse stuck inside a page, a file of many cheap pages, and one that starts cheap and then slows
  down all lose it. Time the grace actually kept a parse in the lane is charged to the client at
  twice its length (`GRACE_WEIGHT`), so the usage order pushes such a client back;

Guarantee, per API process and express slot: a waiting client with the lowest usage gets the next
free slot, which is at most one quantum after it arrives (plus the reader's start-up, about 0.4 s),
and a client that keeps asking gets at least 1/(N+1) of the lane time against N others. It does
not cover the general slots (a long legitimate PDF may hold one for the whole time box) and it is
per process: the lane time of the other API processes serves the clients they receive.

The child gets a minimal environment, an empty working directory, a capped result size and no
stderr (T-A3-8, T-A3-9); see `child_environment` and `_read_capped`.
"""
import asyncio
import atexit
import contextlib
import enum
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import weakref
from collections.abc import Awaitable, Callable
from pathlib import Path

from app.core.config import settings
from app.core.redis_client import RedisUnavailableError, key_prefix, redis_gate
from app.services.pdf_extract import ExtractionReport, PdfExtractionError
from app.services.pdf_fairshare import order_key, should_preempt

# The child imports `app.services.pdf_worker`, so `app/` must be importable (the child runs
# with `-I`, which ignores PYTHONPATH and the working directory, so the path is passed in code).
BACKEND_DIR = Path(__file__).resolve().parents[2]

# `Retry-After` (seconds) the routes send with a "reader busy" answer.
RETRY_AFTER_SECONDS = 5
# The child's result is JSON text (`ensure_ascii`: up to 12 bytes per character); this is the
# slack on top of `MAX_RAW_TEXT_CHARS x 12` for the report and punctuation.
OUTPUT_SLACK_BYTES = 64 * 1024


class PdfReaderBusyError(Exception):
    """No reader slot for this request: the route answers `status_code` with `Retry-After`."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.retry_after = RETRY_AFTER_SECONDS


class PdfClientGoneError(Exception):
    """The client hung up while its PDF waited for or held a reader slot."""


# Reader time per user is counted over this window (seconds).
FAIR_WINDOW_SECONDS = 60.0
# Per-user and per-IP counts of requests that hold or wait for a slot in this API process.
_per_user: dict[str, int] = {}
_per_ip: dict[str, int] = {}
_work_dir: str | None = None


class _Lane(enum.Enum):
    GENERAL = "general"
    EXPRESS = "express"


class _Recent:
    """What one user used of the reader lately: start of the window, seconds spent, last grant."""

    __slots__ = ("window_start", "seconds", "last_served")

    def __init__(self) -> None:
        self.window_start = 0.0
        self.seconds = 0.0
        self.last_served = 0.0


class _Waiter:
    __slots__ = ("user", "ip", "since", "future")  # future: the lane, or None when evicted

    def __init__(self, user: str, ip: str | None, future: "asyncio.Future[_Lane]") -> None:
        self.user = user
        self.ip = ip
        self.since = time.monotonic()
        self.future = future


class _Slots:
    """The slots of one event loop: how many are busy per lane and who waits (T-A3-11)."""

    def __init__(self) -> None:
        self.general_busy = 0
        self.express_busy = 0
        self.waiters: list[_Waiter] = []


_slots: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, _Slots]" = weakref.WeakKeyDictionary()
_recent: dict[str, _Recent] = {}
_recent_ip: dict[str, _Recent] = {}  # the same per client IP (T-A3-14)
# Usage read from Redis at admission: key -> (seconds used in the window, when it was read).
_shared_seen: dict[str, tuple[float, float]] = {}


def _state() -> _Slots:
    """The slot bookkeeping for the running event loop (futures belong to one loop)."""
    loop = asyncio.get_running_loop()
    if loop not in _slots:
        _slots[loop] = _Slots()
    return _slots[loop]


def _express_slots() -> int:
    """Slots set aside as the express lane (at least one slot stays general)."""
    return max(0, min(settings.pdf_extract_reserved_slots, settings.pdf_extract_max_parallel - 1))


def _local_used(table: dict[str, _Recent], key: str, now: float) -> float:
    rec = table.get(key)
    if rec is None or now - rec.window_start >= FAIR_WINDOW_SECONDS:
        return 0.0
    return rec.seconds


def _used_seconds(user: str, now: float, ip: str | None = None) -> float:
    """Reader time used in the current window: the larger of what the account used and what its
    client IP used, each the larger of this process's count and the shared count read from Redis
    (T-A3-14)."""
    used = _local_used(_recent, user, now)
    seen = _shared_seen.get("u:" + user)
    if seen is not None and now - seen[1] < FAIR_WINDOW_SECONDS:
        used = max(used, seen[0])
    if ip is not None:
        used = max(used, _local_used(_recent_ip, ip, now))
        seen = _shared_seen.get("i:" + ip)
        if seen is not None and now - seen[1] < FAIR_WINDOW_SECONDS:
            used = max(used, seen[0])
    return used


def _charge_one(table: dict[str, _Recent], key: str, seconds: float, now: float) -> None:
    rec = table.setdefault(key, _Recent())
    if now - rec.window_start >= FAIR_WINDOW_SECONDS:
        rec.window_start, rec.seconds = now, 0.0
    rec.seconds += seconds
    if len(table) > 4096:  # forget keys whose window has ended (bounded memory)
        for old in [k for k, r in table.items() if now - r.window_start >= FAIR_WINDOW_SECONDS]:
            del table[old]


def _charge(user: str, seconds: float, ip: str | None = None) -> None:
    """Add reader time to the account's and the client IP's count for the current window."""
    now = time.monotonic()
    _charge_one(_recent, user, seconds, now)
    if ip is not None:
        _charge_one(_recent_ip, ip, seconds, now)
    if len(_shared_seen) > 8192:
        for old in [k for k, v in _shared_seen.items() if now - v[1] >= FAIR_WINDOW_SECONDS]:
            del _shared_seen[old]


def _shared_key(kind: str, ident: str) -> str:
    digest = hashlib.sha256(ident.encode("utf-8", "surrogatepass")).hexdigest()[:32]
    return f"{key_prefix()}pdfr:{kind}:{digest}"


def _shared_read(user: str, ip: str | None) -> dict[str, float]:
    """Blocking: the usage Redis holds for this account and IP (empty if Redis cannot answer)."""
    keys = {"u:" + user: _shared_key("u", user)}
    if ip is not None:
        keys["i:" + ip] = _shared_key("i", ip)

    def run(client: object) -> list[object]:
        return client.mget(list(keys.values()))  # type: ignore[attr-defined]

    try:
        values = redis_gate.call(run)
    except RedisUnavailableError:
        return {}
    out: dict[str, float] = {}
    for name, raw in zip(keys, values, strict=True):
        try:
            out[name] = max(0.0, float(raw)) if raw is not None else 0.0
        except (TypeError, ValueError):
            continue
    return out


def _shared_write(user: str, ip: str | None, seconds: float) -> None:
    """Blocking: add reader time to the shared window counters (best effort, never raises)."""
    items = [_shared_key("u", user)] + ([_shared_key("i", ip)] if ip is not None else [])

    def run(client: object) -> None:
        for key in items:
            client.incrbyfloat(key, seconds)  # type: ignore[attr-defined]
            if client.ttl(key) < 0:  # type: ignore[attr-defined]
                client.expire(key, int(FAIR_WINDOW_SECONDS))  # type: ignore[attr-defined]

    with contextlib.suppress(RedisUnavailableError):
        redis_gate.call(run)


def _shared_usable() -> bool:
    return redis_gate.configured and not redis_gate.cooling_down


async def _load_shared(user: str, ip: str | None) -> None:
    """Read the shared usage once at admission, off the event loop. Never raises."""
    if not _shared_usable():
        return
    try:
        values = await asyncio.wait_for(
            asyncio.to_thread(_shared_read, user, ip), settings.redis_timeout_seconds * 2 + 0.5
        )
    except (TimeoutError, Exception):  # noqa: BLE001 - Redis is optional here
        return
    now = time.monotonic()
    for key, seconds in values.items():
        _shared_seen[key] = (seconds, now)


_background: set["asyncio.Future[None]"] = set()


def _spawn(coro: "Awaitable[None]") -> None:
    """Run a best-effort task that may outlive a cancelled request (a strong reference is kept)."""
    task = asyncio.ensure_future(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)


async def _store_shared(user: str, ip: str | None, seconds: float) -> None:
    """Write this parse's reader time to Redis, off the event loop. Never raises."""
    if seconds <= 0 or not _shared_usable():
        return
    with contextlib.suppress(TimeoutError, Exception):
        await asyncio.wait_for(
            asyncio.to_thread(_shared_write, user, ip, seconds),
            settings.redis_timeout_seconds * 4 + 0.5,
        )


def _lane_for(state: _Slots) -> _Lane | None:
    """The lane a waiter may take right now, or None if every slot is busy.

    Who gets a free slot is decided by `_dispatch` (least usage first), not here (T-A3-14): the
    express lane is no longer closed to a client that used its allowance, because a lane that
    is closed to the last user of a busy minute is a lane that sits idle while that user waits.
    The protection against a flood is that a parse in the lane is preempted for waiters that
    have used less (`_preempt_due`)."""
    express = _express_slots()
    if state.general_busy < settings.pdf_extract_max_parallel - express:
        return _Lane.GENERAL
    if state.express_busy < express:
        return _Lane.EXPRESS
    return None


def _waiter_usage(w: _Waiter, now: float) -> float:
    return _used_seconds(w.user, now, w.ip)


def _dispatch(state: _Slots) -> None:
    """Hand free slots to waiters, least reader time used in the last minute first (max-min
    fairness, T-A3-14); ties go to the one served least recently, then to the first to ask."""
    def last_served(w: _Waiter) -> float:
        by_ip = _recent_ip.get(w.ip) if w.ip is not None else None
        by_user = _recent.get(w.user)
        return max(by_user.last_served if by_user else 0.0, by_ip.last_served if by_ip else 0.0)

    now = time.monotonic()
    for waiter in sorted(
        state.waiters, key=lambda w: order_key(_waiter_usage(w, now), last_served(w), w.since)
    ):
        lane = _lane_for(state)
        if lane is None:
            break
        state.waiters.remove(waiter)
        if lane is _Lane.GENERAL:
            state.general_busy += 1
        else:
            state.express_busy += 1
        _recent.setdefault(waiter.user, _Recent()).last_served = time.monotonic()
        if waiter.ip is not None:
            _recent_ip.setdefault(waiter.ip, _Recent()).last_served = time.monotonic()
        waiter.future.set_result(lane)


def _preempt_due(
    state: _Slots, user: str, ip: str | None, running_for: float, progressing: bool = False
) -> bool:
    """Should the express parse of this client stop now because somebody who used less waits?

    A parse that is reading pages and will be done inside the express box at its current page
    rate (`progressing`, see `_Progress.finishes_within`) keeps its turn while its usage is at
    most `PDF_EXTRACT_EXPRESS_SECONDS / 2` ahead of the lightest waiter (T-D8-3), so an honest
    multi-page file of a few seconds can finish. A parse stuck in one page (the hostile bomb)
    gets no grace, and neither does one that would run past the express box (a file of many
    cheap pages, T-R3-6): the box would stop it anyway, so the grace would only be lane time
    taken from the others."""
    now = time.monotonic()
    usage = _used_seconds(user, now, ip) + running_for  # this run is not charged yet
    return should_preempt(
        running_for,
        usage,
        [_waiter_usage(w, now) for w in state.waiters],
        settings.pdf_extract_quantum_seconds,
        grace=settings.pdf_extract_express_seconds / 2 if progressing else 0.0,
    )


def _release(state: _Slots, lane: _Lane) -> None:
    if lane is _Lane.GENERAL:
        state.general_busy -= 1
    else:
        state.express_busy -= 1
    _dispatch(state)


def _empty_work_dir() -> str:
    """An empty private directory for the child's working directory (nothing of the API's)."""
    global _work_dir
    if _work_dir is None or not os.path.isdir(_work_dir):
        _work_dir = tempfile.mkdtemp(prefix="pdf-reader-")
        atexit.register(shutil.rmtree, _work_dir, True)
    return _work_dir


def child_environment() -> dict[str, str]:
    """The only environment variables the reader child gets (T-A3-8).

    No `DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `HF_TOKEN`, `RABBITMQ_URL` or
    anything else of the API's: the child parses hostile files with a C library and needs none
    of them. `PATH` and a UTF-8 `LANG` are enough for Python to start.
    """
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if "SYSTEMROOT" in os.environ:  # Windows needs it to start any process
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return env


def worker_command() -> list[str]:
    """The child process command line, with the limits taken from settings."""
    cpu_seconds = math.ceil(settings.pdf_extract_timeout_seconds) + 2
    bootstrap = (
        f"import sys; sys.path.insert(0, {str(BACKEND_DIR)!r}); "
        "from app.services.pdf_worker import run_as_process; sys.exit(run_as_process())"
    )
    return [
        sys.executable, "-I", "-c", bootstrap,
        str(settings.max_pdf_pages), str(settings.max_raw_text_chars),
        str(settings.pdf_extract_memory_mb), str(cpu_seconds),
    ]


def max_output_bytes() -> int:
    """The most result bytes a healthy child can write (more means a misbehaving child)."""
    return settings.max_raw_text_chars * 12 + OUTPUT_SLACK_BYTES


async def _until_disconnected(check: Callable[[], Awaitable[bool]] | None) -> None:
    """Return when `check()` says the client is gone; never return without a `check`.

    `Request.is_disconnected` runs inside an anyio cancel scope that can swallow a plain
    `Task.cancel()` aimed at this task, so the loop also looks at `cancelling()` itself.
    """
    if check is None:
        await asyncio.Event().wait()
    task = asyncio.current_task()
    while not await check():
        if task is not None and task.cancelling():
            raise asyncio.CancelledError
        await asyncio.sleep(0.2)


async def _cancel(*tasks: "asyncio.Future | None") -> None:
    """Cancel the tasks and wait (briefly) until they have stopped; never raises."""
    live = [t for t in tasks if t is not None]
    for task in live:
        if not task.done():
            task.cancel()
    if live:
        await asyncio.wait(live, timeout=2)
    for task in live:
        if task.done() and not task.cancelled():
            task.exception()  # mark as retrieved


def _admit(user_id: str | None, client_ip: str | None) -> None:
    """Count this request against its user's and its IP's cap, or refuse it with `429`."""
    if user_id is not None and _per_user.get(user_id, 0) >= settings.pdf_extract_max_per_user:
        raise PdfReaderBusyError(
            429,
            "Another PDF of yours is still being read; wait for it to finish and try again",
        )
    if client_ip is not None and _per_ip.get(client_ip, 0) >= settings.pdf_extract_max_per_ip:
        raise PdfReaderBusyError(
            429,
            "Another PDF from your network is still being read; wait for it to finish and try again",
        )
    if user_id is not None:
        _per_user[user_id] = _per_user.get(user_id, 0) + 1
    if client_ip is not None:
        _per_ip[client_ip] = _per_ip.get(client_ip, 0) + 1


def _leave_one(counts: dict[str, int], key: str | None) -> None:
    if key is None:
        return
    left = counts.get(key, 1) - 1
    if left > 0:
        counts[key] = left
    else:
        counts.pop(key, None)


def _leave(user_id: str | None, client_ip: str | None) -> None:
    _leave_one(_per_user, user_id)
    _leave_one(_per_ip, client_ip)


def _make_room(state: _Slots, newcomer: _Waiter) -> None:
    """Keep at most `PDF_EXTRACT_MAX_WAITING` requests in the queue of this process (T-D8-2).

    A queued upload holds its request body (up to 10 MB) and a task for up to the queue wait.
    When the queue is full the waiter that used the MOST reader time is answered `503` (the
    newcomer itself if that is the newcomer), so a flood of addresses cannot fill the queue and
    keep out a client that used little."""
    cap = settings.pdf_extract_max_waiting
    if cap <= 0 or len(state.waiters) < cap:
        return
    now = time.monotonic()
    worst = max(state.waiters, key=lambda w: (_waiter_usage(w, now), -w.since))
    if _waiter_usage(worst, now) <= _waiter_usage(newcomer, now):
        raise PdfReaderBusyError(503, "The PDF reader queue is full; try again in a few seconds")
    state.waiters.remove(worst)
    if not worst.future.done():
        worst.future.set_result(None)  # type: ignore[arg-type]


async def _acquire_slot(
    user: str, check: Callable[[], Awaitable[bool]] | None, ip: str | None = None
) -> tuple[_Slots, _Lane]:
    """Wait for a reader slot for at most `PDF_EXTRACT_QUEUE_WAIT_SECONDS`."""
    state = _state()
    waiter = _Waiter(user, ip, asyncio.get_running_loop().create_future())
    _make_room(state, waiter)
    state.waiters.append(waiter)
    _dispatch(state)
    gone = asyncio.ensure_future(_until_disconnected(check)) if check else None
    lane: _Lane | None = None
    hung_up = False
    try:
        try:
            if not waiter.future.done():
                await asyncio.wait(
                    [t for t in (waiter.future, gone) if t is not None],
                    timeout=settings.pdf_extract_queue_wait_seconds,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            if waiter.future.done() and not waiter.future.cancelled():
                lane = waiter.future.result()
            else:
                hung_up = gone is not None and gone.done() and not gone.cancelled()
        finally:
            await _cancel(gone)
    except BaseException:
        if lane is not None:  # cancelled after the slot was handed over: give it back
            _release(state, lane)
        raise
    finally:
        if lane is None:  # no slot: leave the queue (a slot granted in the meantime is returned)
            if waiter in state.waiters:
                state.waiters.remove(waiter)
            if waiter.future.done() and not waiter.future.cancelled():
                granted = waiter.future.result()
                if granted is not None:  # None: pushed out of a full queue
                    _release(state, granted)
            else:
                waiter.future.cancel()
    if lane is None:
        if hung_up:
            raise PdfClientGoneError
        raise PdfReaderBusyError(503, "The PDF reader is busy right now; try again in a few seconds")
    return state, lane


async def _feed(proc: asyncio.subprocess.Process, data: bytes) -> None:
    """Write the PDF to the child's stdin, then close it. A child that died early is fine."""
    try:
        proc.stdin.write(data)
        await proc.stdin.drain()
        proc.stdin.close()
    except (BrokenPipeError, ConnectionResetError):
        pass


GRACE_WEIGHT = 2.0  # a parse that was kept in the express lane by the grace is charged this many times its time
RECENT_PAGES = 6  # the page rate is measured over the last pages, not since the first one (T-R4-6)


class _Progress:
    """What the reader child reported: the page count (`N <count>` line), one `P` line per page,
    and when the latest pages were finished."""

    __slots__ = ("pages", "total", "at", "recent", "graced")

    def __init__(self) -> None:
        self.pages = 0
        self.total = 0
        self.at = 0.0
        self.recent: list[float] = []  # arrival times of the last RECENT_PAGES pages
        self.graced = False  # the grace kept this parse in the lane against a waiter

    def note(self, buffer: bytes) -> None:
        if not self.total:
            head = _TOTAL_LINE.search(buffer)
            if head:
                self.total = int(head.group(1))
        pages = buffer.count(b"P\n")
        if pages > self.pages:
            now = time.monotonic()
            for _ in range(min(pages - self.pages, RECENT_PAGES)):
                self.recent.append(now)
            del self.recent[:-RECENT_PAGES]
            self.pages, self.at = pages, now

    def active(self, within: float) -> bool:
        return self.pages > 0 and time.monotonic() - self.at <= within

    def finishes_within(self, elapsed: float, limit: float, max_gap: float) -> bool:
        """Is this parse reading pages at a pace that ends inside `limit` seconds of reader time?

        Judged again at every check (T-R3-6, T-R4-6), on the RECENT pace only, so a file that
        starts cheap and slows down loses the grace as soon as the slow pages show:
        * no page for `max_gap` seconds (a stall) is no grace at once;
        * the time per page over the last `RECENT_PAGES` pages times the pages still to read,
          added to the time already spent, must fit in `limit`;
        * the page count must be known and at least 3 pages done."""
        now = time.monotonic()
        if self.total <= 0 or self.pages < 3 or len(self.recent) < 3 or now - self.at > max_gap:
            return False
        per_page = (self.recent[-1] - self.recent[0]) / (len(self.recent) - 1)
        return elapsed + max(self.total - self.pages, 0) * per_page <= limit


_TOTAL_LINE = re.compile(rb"(?:^|\n)N (\d+)\n")


async def _read_capped(
    proc: asyncio.subprocess.Process, cap: int, progress: "_Progress | None" = None
) -> bytes:
    """Read the child's stdout up to `cap` bytes; more raises `PdfExtractionError` (T-A3-9)."""
    buffer = bytearray()
    while True:
        chunk = await proc.stdout.read(65536)
        if not chunk:
            return bytes(buffer)
        buffer += chunk
        if progress is not None and len(buffer) < 65536:
            progress.note(bytes(buffer))
        if len(buffer) > cap:
            raise PdfExtractionError(
                "This PDF could not be read: the reader produced more output than allowed"
            )


async def _discard(stream: asyncio.StreamReader) -> None:
    while await stream.read(65536):
        pass


class _ExpressTimeoutError(Exception):
    """The reader did not finish inside the express lane's short time box."""


class _PreemptedError(Exception):
    """The express slot was taken back because a client that used less reader time was waiting."""


PREEMPT_CHECK_SECONDS = 0.25  # how often a parse in the express lane looks at the waiters


async def _run_child(
    data: bytes,
    check: Callable[[], Awaitable[bool]] | None,
    lane: _Lane,
    state: _Slots | None = None,
    user: str = "",
    ip: str | None = None,
    prog: "_Progress | None" = None,
) -> bytes:
    timeout = settings.pdf_extract_timeout_seconds
    if lane is _Lane.EXPRESS:
        timeout = min(timeout, settings.pdf_extract_express_seconds)
    proc = await asyncio.create_subprocess_exec(
        *worker_command(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,  # nothing from the child (which saw the document) is logged
        cwd=_empty_work_dir(),
        env=child_environment(),
    )
    feeder = asyncio.ensure_future(_feed(proc, data))
    prog = prog if prog is not None else _Progress()
    reader = asyncio.ensure_future(_read_capped(proc, max_output_bytes(), prog))
    gone = asyncio.ensure_future(_until_disconnected(check)) if check else None
    try:
        began = time.monotonic()
        while True:
            left = timeout - (time.monotonic() - began)
            if left <= 0:
                break
            await asyncio.wait(
                [t for t in (reader, gone) if t is not None],
                timeout=min(left, PREEMPT_CHECK_SECONDS) if lane is _Lane.EXPRESS else left,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if reader.done() or (gone is not None and gone.done()):
                break
            if lane is _Lane.EXPRESS and state is not None:
                ran = time.monotonic() - began
                quantum = settings.pdf_extract_quantum_seconds
                graced = prog.active(quantum * 2) and prog.finishes_within(
                    ran, settings.pdf_extract_express_seconds, quantum / 2
                )
                if graced and ran >= quantum and state.waiters:
                    prog.graced = True  # charged at GRACE_WEIGHT when the run ends
                if _preempt_due(state, user, ip, ran, graced):
                    raise _PreemptedError
        if reader.done():
            return reader.result()  # raises PdfExtractionError if the output was over the cap
        if gone is not None and gone.done():
            raise PdfClientGoneError
        if lane is _Lane.EXPRESS and timeout < settings.pdf_extract_timeout_seconds:
            raise _ExpressTimeoutError
        raise PdfExtractionError(f"Reading this PDF took too long (over {timeout:g} s)")
    finally:
        if proc.returncode is None:  # timeout, cap hit, hang-up, or the request was cancelled
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
        await _cancel(feeder, reader, gone)
        # A killed child's pipe must be read to its end, or asyncio never reports the exit
        # (the transport stays paused while unread output is buffered). It holds at most a
        # few hundred KB after the kill, which are thrown away.
        with contextlib.suppress(Exception):
            await asyncio.wait_for(_discard(proc.stdout), 5)
        await proc.wait()


async def extract_pdf_text_isolated(
    data: bytes,
    *,
    user_id: str | None = None,
    client_ip: str | None = None,
    is_disconnected: Callable[[], Awaitable[bool]] | None = None,
) -> tuple[str, ExtractionReport]:
    """Return ``(text, report)`` like `extract_pdf_text`, computed in a killable child process.

    `user_id` applies the per-user cap and the fair order, `client_ip` the per-IP cap,
    `is_disconnected` (for example `starlette.requests.Request.is_disconnected`) stops work for a
    client that hung up. Raises `PdfExtractionError` (the file is the problem, `422`),
    `PdfReaderBusyError` (`429`/`503`, retry later) or `PdfClientGoneError`.
    """
    _admit(user_id, client_ip)
    try:
        await _load_shared(user_id or "", client_ip)
        state, lane = await _acquire_slot(user_id or "", is_disconnected, client_ip)
        started = time.monotonic()
        prog = _Progress()
        try:
            stdout = await _run_child(
                data, is_disconnected, lane, state, user_id or "", client_ip, prog
            )
        except _PreemptedError:
            raise PdfReaderBusyError(
                503,
                "The PDF reader is shared with other users right now and this file needs "
                "more than its turn; try again in a few seconds",
            ) from None
        except _ExpressTimeoutError:
            raise PdfReaderBusyError(
                503,
                "The PDF reader is busy and this file needs more time than a quick read; "
                "try again in a few seconds",
            ) from None
        finally:
            used = (time.monotonic() - started) * (GRACE_WEIGHT if prog.graced else 1.0)
            _charge(user_id or "", used, client_ip)
            _release(state, lane)
            _spawn(_store_shared(user_id or "", client_ip, used))
    finally:
        _leave(user_id, client_ip)

    try:
        # The result is the last line: PyMuPDF may print a notice of its own before it
        # (for example its deprecation warning for `import fitz`).
        result = json.loads(stdout.strip().splitlines()[-1])
        if "error" in result:
            raise PdfExtractionError(str(result["error"]))
        return str(result["text"]), ExtractionReport(**result["report"])
    except PdfExtractionError:
        raise
    except (ValueError, KeyError, TypeError, IndexError):
        # The child died (memory or CPU limit, crash) before it wrote a result.
        raise PdfExtractionError(
            "This PDF could not be read: the reader stopped before it finished "
            "(it may be damaged or need more memory than is allowed)"
        ) from None
