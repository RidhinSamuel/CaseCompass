"""Child process that reads one PDF.

Run as `python -m app.services.pdf_worker MAX_PAGES MAX_CHARS MEMORY_MB CPU_SECONDS`.

PyMuPDF does its work in C code that keeps the Python GIL for seconds on a hostile file (one
content stream that inflates to hundreds of MB), which freezes every thread of the API, and a
thread cannot be killed. So the API never parses a PDF itself: `pdf_isolation` starts this
process, writes the PDF bytes to its stdin and kills it if it overruns the time box (T-A3-1).

Protocol: stdin = the PDF bytes; the last line of stdout = one JSON object, either
`{"text": ..., "report": {...}}` or `{"error": "<message for the user>"}`. The library may print
a notice before it; stderr is discarded by the parent, so no document text can reach a log.
The process limits its own memory (`RLIMIT_AS`) and CPU time (`RLIMIT_CPU`) before it opens the
file (0 = no cap); a process that hits a limit dies and the parent answers `422`.
"""
import json
import sys

from app.services.pdf_extract import PdfExtractionError, extract_pdf_text


def apply_limits(memory_mb: int, cpu_seconds: int) -> None:
    """Cap this process's address space and CPU time (0 = no cap). No-op without `resource`."""
    try:
        import resource
    except ImportError:  # not a POSIX system
        return
    if memory_mb > 0:
        limit = memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    if cpu_seconds > 0:
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))


def run(data: bytes, max_pages: int, max_chars: int) -> dict:
    """Extract the text and return the JSON-able result described in the module docstring."""
    try:
        text, report = extract_pdf_text(data, max_pages=max_pages, max_chars=max_chars)
    except PdfExtractionError as exc:
        return {"error": str(exc)}
    except MemoryError:
        return {"error": "This PDF needs more memory to read than is allowed"}
    return {"text": text, "report": report.to_dict()}


def main() -> int:
    max_pages, max_chars = int(sys.argv[1]), int(sys.argv[2])
    apply_limits(int(sys.argv[3]), int(sys.argv[4]))
    data = sys.stdin.buffer.read()
    sys.stdout.write("\n" + json.dumps(run(data, max_pages, max_chars)) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised through a real subprocess
    sys.exit(main())
