"""Child process that reads one PDF.

Run as `python -m app.services.pdf_worker MAX_PAGES MAX_CHARS MEMORY_MB CPU_SECONDS` (the API
starts it through `pdf_isolation.worker_command`, which runs `run_as_process`).

PyMuPDF does its work in C code that keeps the Python GIL for seconds on a hostile file (one
content stream that inflates to hundreds of MB), which freezes every thread of the API, and a
thread cannot be killed. So the API never parses a PDF itself: `pdf_isolation` starts this
process, writes the PDF bytes to its stdin and kills it if it overruns the time box (T-A3-1).

Protocol: stdin = the PDF bytes; the last line of stdout = one JSON object, either
`{"text": ..., "report": {...}}` or `{"error": "<message for the user>"}`. The library may print
a notice before it, and the process writes `N <page count>` and one line `P` per page it has read before the
result (progress for the fair share, T-D8-3); stderr is discarded by the parent, so no document text can reach a log.
The process limits its own memory (`RLIMIT_AS`) and CPU time (`RLIMIT_CPU`) before it opens the
file (0 = no cap); a process that hits a limit dies and the parent answers `422`.

Hardening for a process that parses hostile files with a C library:

* It never imports `app.core.config`, so it does not read `.env` or the API's settings, and the
  parent starts it with a minimal environment (`pdf_isolation.child_environment`) (T-A3-8).
* `run_as_process` points file descriptors 1 and 2 at the null device before the PDF is opened,
  so MuPDF's own error messages (megabytes on a damaged file) never reach the parent; only the
  one result line is written, to a private copy of the original stdout (T-A3-9).
* It asks the kernel to pick it first if the container runs out of memory (T-A3-10).
"""
import json
import os
import sys
from collections.abc import Callable

from app.services.pdf_extract import PdfExtractionError, extract_pdf_text


def prefer_as_oom_victim() -> None:
    """Make the kernel's out-of-memory killer choose this process before the API (T-A3-10).

    Raising one's own `oom_score_adj` needs no privilege. Silently skipped where /proc has none.
    """
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("1000")
    except OSError:
        pass


def apply_limits(memory_mb: int, cpu_seconds: int) -> None:
    """Cap this process's address space and CPU time (0 = no cap). No-op without `resource`.

    When any cap is set it also marks the process as the preferred out-of-memory victim (see
    `prefer_as_oom_victim`); with both at 0 nothing at all is changed.
    """
    if memory_mb > 0 or cpu_seconds > 0:
        prefer_as_oom_victim()
    try:
        import resource
    except ImportError:  # not a POSIX system
        return
    if memory_mb > 0:
        limit = memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    if cpu_seconds > 0:
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))


def run(data: bytes, max_pages: int, max_chars: int, progress: Callable[[int, int], None] | None = None) -> dict:
    """Extract the text and return the JSON-able result described in the module docstring."""
    try:
        text, report = extract_pdf_text(
            data, max_pages=max_pages, max_chars=max_chars, progress=progress
        )
    except PdfExtractionError as exc:
        return {"error": str(exc)}
    except MemoryError:
        return {"error": "This PDF needs more memory to read than is allowed"}
    return {"text": text, "report": report.to_dict()}


def main() -> int:
    max_pages, max_chars = int(sys.argv[1]), int(sys.argv[2])
    apply_limits(int(sys.argv[3]), int(sys.argv[4]))
    data = sys.stdin.buffer.read()

    def progress(number: int, count: int) -> None:
        # The first call writes "N <page count>", then one line "P" per page read: the API uses
        # them to tell a file that is read page by page and will be done soon from one stuck in a
        # single page or one with too many pages for the express lane (T-D8-3, T-R3-6). The
        # result is still the last line.
        if number == 1:
            sys.stdout.write(f"N {count}\n")
        sys.stdout.write("P\n")
        sys.stdout.flush()

    sys.stdout.write("\n" + json.dumps(run(data, max_pages, max_chars, progress)) + "\n")
    sys.stdout.flush()
    return 0


def run_as_process() -> int:  # pragma: no cover - exercised through a real subprocess
    """`main`, with everything but the result line discarded (T-A3-9)."""
    result_stream = os.fdopen(os.dup(1), "w")
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)  # MuPDF writes its messages to fd 1 and 2 from C code
    os.dup2(null, 2)
    os.close(null)
    sys.stdout = result_stream
    return main()


if __name__ == "__main__":  # pragma: no cover - exercised through a real subprocess
    sys.exit(run_as_process())
