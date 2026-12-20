"""Read a PDF in a child process that is killed if it overruns the time box (T-A3-1).

PyMuPDF holds the GIL inside single C calls (up to several seconds on a PDF whose content
stream inflates to hundreds of MB), so a thread (`asyncio.to_thread`) does not keep the event
loop free and cannot be stopped. Here the parse runs in `app.services.pdf_worker`, a separate
Python process: the API loop only waits on pipes, `PDF_EXTRACT_TIMEOUT_SECONDS` is a hard wall
clock limit that kills the process, and `PDF_EXTRACT_MEMORY_MB` caps its memory. Every failure
(timeout, crash, limit hit, bad output) becomes a `PdfExtractionError`, which the route answers
with `422`. At most `PDF_EXTRACT_MAX_PARALLEL` children run at once per API process.
"""
import asyncio
import json
import math
import subprocess
import sys
import weakref
from pathlib import Path

from app.core.config import settings
from app.services.pdf_extract import ExtractionReport, PdfExtractionError

# `python -m app.services.pdf_worker` must run from the directory that contains `app/`.
BACKEND_DIR = Path(__file__).resolve().parents[2]

_slots: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = (
    weakref.WeakKeyDictionary()
)


def _slot() -> asyncio.Semaphore:
    """The concurrency limit for the running event loop (an asyncio lock belongs to one loop)."""
    loop = asyncio.get_running_loop()
    if loop not in _slots:
        _slots[loop] = asyncio.Semaphore(settings.pdf_extract_max_parallel)
    return _slots[loop]


def worker_command() -> list[str]:
    """The child process command line, with the limits taken from settings."""
    cpu_seconds = math.ceil(settings.pdf_extract_timeout_seconds) + 2
    return [
        sys.executable, "-m", "app.services.pdf_worker",
        str(settings.max_pdf_pages), str(settings.max_raw_text_chars),
        str(settings.pdf_extract_memory_mb), str(cpu_seconds),
    ]


async def extract_pdf_text_isolated(data: bytes) -> tuple[str, ExtractionReport]:
    """Return ``(text, report)`` like `extract_pdf_text`, computed in a killable child process."""
    timeout = settings.pdf_extract_timeout_seconds
    async with _slot():
        proc = await asyncio.create_subprocess_exec(
            *worker_command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,  # nothing from the child (which saw the document) is logged
            cwd=BACKEND_DIR,
        )
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(data), timeout)
        except TimeoutError:
            raise PdfExtractionError(
                f"Reading this PDF took too long (over {timeout:g} s)"
            ) from None
        finally:
            if proc.returncode is None:  # timeout, or the request was cancelled
                proc.kill()
            await proc.wait()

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
