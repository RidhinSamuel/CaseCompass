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

Fairness between accounts (T-A3-11), also per API process (no shared state):

* one client IP may hold at most `PDF_EXTRACT_MAX_PER_IP` parses (running or waiting), however
  many accounts it registers (`429`);
* the last `PDF_EXTRACT_RESERVED_SLOTS` slots are an express lane. A parse there is stopped
  after `PDF_EXTRACT_EXPRESS_SECONDS` (`503`, retry), and only a user who used less than that
  much reader time in the last minute may take it. Accounts that keep slow PDFs in the reader
  use up their reader time, so they cannot hold the express lane, and a user with no recent
  reader use can start a normal parse even when the other slots are full;
* when a slot frees up, the waiter whose user was served least recently gets it (round-robin
  by user), not the one that asked first.

Residual risk: the counters live in each API process, so an attacker with enough accounts and
IPs still fills the general slots of every process, and a user can hold one slot in each of
`WEB_CONCURRENCY` processes. Shared counters need Redis (planned).

The child gets a minimal environment, an empty working directory, a capped result size and no
stderr (T-A3-8, T-A3-9); see `child_environment` and `_read_capped`.
"""
import asyncio
import atexit
import contextlib
import enum
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import weakref
from collections.abc import Awaitable, Callable
from pathlib import Path

from app.core.config import settings
from app.services.pdf_extract import ExtractionReport, PdfExtractionError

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
    __slots__ = ("user", "since", "future")

    def __init__(self, user: str, future: "asyncio.Future[_Lane]") -> None:
        self.user = user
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


def _state() -> _Slots:
    """The slot bookkeeping for the running event loop (futures belong to one loop)."""
    loop = asyncio.get_running_loop()
    if loop not in _slots:
        _slots[loop] = _Slots()
    return _slots[loop]


def _express_slots() -> int:
    """Slots set aside as the express lane (at least one slot stays general)."""
    return max(0, min(settings.pdf_extract_reserved_slots, settings.pdf_extract_max_parallel - 1))


def _used_seconds(user: str, now: float) -> float:
    rec = _recent.get(user)
    if rec is None or now - rec.window_start >= FAIR_WINDOW_SECONDS:
        return 0.0
    return rec.seconds


def _charge(user: str, seconds: float) -> None:
    """Add reader time to the user's count for the current window."""
    now = time.monotonic()
    rec = _recent.setdefault(user, _Recent())
    if now - rec.window_start >= FAIR_WINDOW_SECONDS:
        rec.window_start, rec.seconds = now, 0.0
    rec.seconds += seconds
    if len(_recent) > 4096:  # forget users whose window has ended (bounded memory)
        for key in [k for k, r in _recent.items() if now - r.window_start >= FAIR_WINDOW_SECONDS]:
            del _recent[key]


def _lane_for(state: _Slots, user: str) -> _Lane | None:
    """The lane this user may take right now, or None if every slot it may use is busy."""
    express = _express_slots()
    if state.general_busy < settings.pdf_extract_max_parallel - express:
        return _Lane.GENERAL
    if (
        state.express_busy < express
        and _used_seconds(user, time.monotonic()) < settings.pdf_extract_express_seconds
    ):
        return _Lane.EXPRESS
    return None


def _dispatch(state: _Slots) -> None:
    """Hand free slots to waiters, least recently served user first (round-robin by user)."""
    for waiter in sorted(
        state.waiters,
        key=lambda w: (_recent[w.user].last_served if w.user in _recent else 0.0, w.since),
    ):
        lane = _lane_for(state, waiter.user)
        if lane is None:
            continue
        state.waiters.remove(waiter)
        if lane is _Lane.GENERAL:
            state.general_busy += 1
        else:
            state.express_busy += 1
        _recent.setdefault(waiter.user, _Recent()).last_served = time.monotonic()
        waiter.future.set_result(lane)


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


async def _acquire_slot(
    user: str, check: Callable[[], Awaitable[bool]] | None
) -> tuple[_Slots, _Lane]:
    """Wait for a reader slot for at most `PDF_EXTRACT_QUEUE_WAIT_SECONDS`."""
    state = _state()
    waiter = _Waiter(user, asyncio.get_running_loop().create_future())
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
                _release(state, waiter.future.result())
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


async def _read_capped(proc: asyncio.subprocess.Process, cap: int) -> bytes:
    """Read the child's stdout up to `cap` bytes; more raises `PdfExtractionError` (T-A3-9)."""
    buffer = bytearray()
    while True:
        chunk = await proc.stdout.read(65536)
        if not chunk:
            return bytes(buffer)
        buffer += chunk
        if len(buffer) > cap:
            raise PdfExtractionError(
                "This PDF could not be read: the reader produced more output than allowed"
            )


async def _discard(stream: asyncio.StreamReader) -> None:
    while await stream.read(65536):
        pass


class _ExpressTimeoutError(Exception):
    """The reader did not finish inside the express lane's short time box."""


async def _run_child(
    data: bytes, check: Callable[[], Awaitable[bool]] | None, lane: _Lane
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
    reader = asyncio.ensure_future(_read_capped(proc, max_output_bytes()))
    gone = asyncio.ensure_future(_until_disconnected(check)) if check else None
    try:
        await asyncio.wait(
            [t for t in (reader, gone) if t is not None],
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )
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
        state, lane = await _acquire_slot(user_id or "", is_disconnected)
        started = time.monotonic()
        try:
            stdout = await _run_child(data, is_disconnected, lane)
        except _ExpressTimeoutError:
            raise PdfReaderBusyError(
                503,
                "The PDF reader is busy and this file needs more time than a quick read; "
                "try again in a few seconds",
            ) from None
        finally:
            _charge(user_id or "", time.monotonic() - started)
            _release(state, lane)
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
