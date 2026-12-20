"""PDF parsing in a killable child process (T-A3-1): limits, failure modes, worker protocol."""
import asyncio
import io
import json
import sys
import time

import fitz
import pytest

from app.core.config import settings
from app.services import pdf_isolation, pdf_worker
from app.services.pdf_extract import PdfExtractionError

pytestmark = pytest.mark.unit


def _pdf(pages: int = 1, text: str = "Hello judgment") -> bytes:
    doc = fitz.open()
    for _ in range(pages):
        doc.new_page().insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_isolated_extraction_returns_text_and_report():
    text, report = asyncio.run(pdf_isolation.extract_pdf_text_isolated(_pdf(2)))
    assert "Hello judgment" in text
    assert report.page_count == 2 and report.text_page_count == 2


def test_isolated_extraction_reports_user_errors_from_the_child(monkeypatch):
    monkeypatch.setattr(settings, "max_pdf_pages", 1)
    with pytest.raises(PdfExtractionError, match="1 pages"):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(_pdf(2)))
    with pytest.raises(PdfExtractionError, match="not a valid"):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(b"%PDF-1.4 garbage"))


def test_text_cap_is_enforced_in_the_child(monkeypatch):
    monkeypatch.setattr(settings, "max_raw_text_chars", 10)
    with pytest.raises(PdfExtractionError, match="longer than 10 characters"):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(_pdf()))


def test_child_that_dies_gives_a_plain_error(monkeypatch):
    monkeypatch.setattr(pdf_isolation, "worker_command",
                        lambda: [sys.executable, "-c", "import os; os._exit(9)"])
    with pytest.raises(PdfExtractionError, match="reader stopped"):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(_pdf()))


def test_child_that_prints_garbage_gives_a_plain_error(monkeypatch):
    monkeypatch.setattr(pdf_isolation, "worker_command",
                        lambda: [sys.executable, "-c", "print('{not json')"])
    with pytest.raises(PdfExtractionError, match="reader stopped"):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(_pdf()))


def test_timeout_kills_the_child(monkeypatch):
    monkeypatch.setattr(settings, "pdf_extract_timeout_seconds", 0.3)
    monkeypatch.setattr(pdf_isolation, "worker_command",
                        lambda: [sys.executable, "-c", "import time; time.sleep(60)"])
    procs = []
    real = asyncio.create_subprocess_exec

    async def spy(*a, **k):
        procs.append(await real(*a, **k))
        return procs[-1]

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spy)
    with pytest.raises(PdfExtractionError, match="too long"):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(_pdf()))
    assert procs[0].returncode == -9  # SIGKILL


def test_parallel_children_are_limited(monkeypatch):
    """With one slot, three children that each take 0.4 s run one after another."""
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 1)
    answer = json.dumps({"text": "x", "report": {"page_count": 1, "text_page_count": 1}})
    monkeypatch.setattr(
        pdf_isolation, "worker_command",
        lambda: [sys.executable, "-c", f"import time; time.sleep(0.4); print({answer!r})"],
    )

    async def three():
        t0 = time.monotonic()
        await asyncio.gather(*[pdf_isolation.extract_pdf_text_isolated(b"x") for _ in range(3)])
        return time.monotonic() - t0

    assert asyncio.run(three()) >= 1.1


def test_memory_limit_stops_a_greedy_child():
    """The worker caps its own address space; allocating past it fails instead of growing."""
    code = (
        "from app.services.pdf_worker import apply_limits; apply_limits(300, 0)\n"
        "try:\n    bytearray(600 * 1024 * 1024)\nexcept MemoryError:\n    print('limited')\n"
    )
    import subprocess

    out = subprocess.run([sys.executable, "-c", code], cwd=pdf_isolation.BACKEND_DIR,
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip().endswith("limited"), out


def test_worker_run_and_main_protocol(monkeypatch, capsysbinary):
    assert "error" in pdf_worker.run(b"nope", 500, 1000)
    ok = pdf_worker.run(_pdf(), 500, 1000)
    assert ok["report"]["page_count"] == 1

    class Stdin:
        buffer = io.BytesIO(_pdf())

    out = io.StringIO()
    monkeypatch.setattr(sys, "argv", ["pdf_worker", "500", "1000", "0", "0"])
    monkeypatch.setattr(sys, "stdin", Stdin)
    monkeypatch.setattr(sys, "stdout", out)
    assert pdf_worker.main() == 0
    assert json.loads(out.getvalue().strip().splitlines()[-1])["text"] == "Hello judgment"


def test_worker_memory_error_is_a_plain_error(monkeypatch):
    def boom(*_a, **_k):
        raise MemoryError

    monkeypatch.setattr(pdf_worker, "extract_pdf_text", boom)
    assert "memory" in pdf_worker.run(b"x", 1, 1)["error"]


def test_apply_limits_zero_is_a_noop():
    pdf_worker.apply_limits(0, 0)
