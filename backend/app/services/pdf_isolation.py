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

The child gets a minimal environment, an empty working directory, a capped result size and no
stderr (T-A3-8, T-A3-9); see `child_environment` and `_read_capped`.
"""
import asyncio
import atexit
import contextlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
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


_slots: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = (
    weakref.WeakKeyDictionary()
)
# Per-user count of requests that hold or wait for a slot in this API process.
_per_user: dict[str, int] = {}
_work_dir: str | None = None


def _slot() -> asyncio.Semaphore:
    """The concurrency limit for the running event loop (an asyncio lock belongs to one loop)."""
    loop = asyncio.get_running_loop()
    if loop not in _slots:
        _slots[loop] = asyncio.Semaphore(settings.pdf_extract_max_parallel)
    return _slots[loop]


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


def _admit(user_id: str | None) -> None:
    """Count this request against its user's cap, or refuse it with `429`."""
    if user_id is None:
        return
    if _per_user.get(user_id, 0) >= settings.pdf_extract_max_per_user:
        raise PdfReaderBusyError(
            429,
            "Another PDF of yours is still being read; wait for it to finish and try again",
        )
    _per_user[user_id] = _per_user.get(user_id, 0) + 1


def _leave(user_id: str | None) -> None:
    if user_id is None:
        return
    left = _per_user.get(user_id, 1) - 1
    if left > 0:
        _per_user[user_id] = left
    else:
        _per_user.pop(user_id, None)


async def _acquire_slot(check: Callable[[], Awaitable[bool]] | None) -> asyncio.Semaphore:
    """Wait for a reader slot for at most `PDF_EXTRACT_QUEUE_WAIT_SECONDS`."""
    slot = _slot()
    acquiring = asyncio.ensure_future(slot.acquire())
    gone = asyncio.ensure_future(_until_disconnected(check)) if check else None
    handed_over = False
    hung_up = False
    try:
        await asyncio.wait(
            [t for t in (acquiring, gone) if t is not None],
            timeout=settings.pdf_extract_queue_wait_seconds,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if acquiring.done() and not acquiring.cancelled():
            handed_over = True
            return slot
        hung_up = gone is not None and gone.done() and not gone.cancelled()
    finally:
        await _cancel(gone)
        if not handed_over:
            await _cancel(acquiring)
            if acquiring.done() and not acquiring.cancelled():  # won the race with the cancel
                slot.release()
    if hung_up:
        raise PdfClientGoneError
    raise PdfReaderBusyError(503, "The PDF reader is busy right now; try again in a few seconds")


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


async def _run_child(data: bytes, check: Callable[[], Awaitable[bool]] | None) -> bytes:
    timeout = settings.pdf_extract_timeout_seconds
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
    is_disconnected: Callable[[], Awaitable[bool]] | None = None,
) -> tuple[str, ExtractionReport]:
    """Return ``(text, report)`` like `extract_pdf_text`, computed in a killable child process.

    `user_id` applies the per-user cap, `is_disconnected` (for example
    `starlette.requests.Request.is_disconnected`) stops work for a client that hung up. Raises
    `PdfExtractionError` (the file is the problem, `422`), `PdfReaderBusyError` (`429`/`503`, retry
    later) or `PdfClientGoneError`.
    """
    _admit(user_id)
    try:
        slot = await _acquire_slot(is_disconnected)
        try:
            stdout = await _run_child(data, is_disconnected)
        finally:
            slot.release()
    finally:
        _leave(user_id)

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
