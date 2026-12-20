"""Retest A3: regression tests for new defects T-A3-7, T-A3-8, T-A3-9 (PDF reader process).

Each test is a strict xfail until its defect is fixed; then the marker must be removed.
The child process is replaced by a tiny `python -c` script, so no real PDF is needed.
"""
import asyncio
import contextlib
import json
import os
import sys
import time

import pytest

from app.core.config import settings
from app.services import pdf_isolation
from app.services.pdf_extract import PdfExtractionError

pytestmark = pytest.mark.unit


# --- T-A3-7 ----------------------------------------------------------------------

@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A3-7: waiting for a PDF reader slot is unbounded, so queued (even "
                   "abandoned) uploads delay every later upload by N x the time box")
def test_waiting_for_a_reader_slot_is_bounded(monkeypatch):
    """Six uploads, one slot, a reader that never finishes: none may wait ~6 time boxes."""
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 1)
    monkeypatch.setattr(settings, "pdf_extract_timeout_seconds", 0.5)
    monkeypatch.setattr(pdf_isolation, "worker_command",
                        lambda: [sys.executable, "-c", "import time; time.sleep(60)"])

    async def one():
        t0 = time.monotonic()
        # Any refusal (422, busy) is fine; only the delay is tested.
        with contextlib.suppress(Exception):
            await pdf_isolation.extract_pdf_text_isolated(b"%PDF-1.4")
        return time.monotonic() - t0

    async def six():
        return await asyncio.gather(*[one() for _ in range(6)])

    waits = asyncio.run(six())
    # Fixed behaviour: answered within about two time boxes (a refusal or a bounded wait).
    assert max(waits) < 2 * 0.5 + 1.0, f"slowest upload waited {max(waits):.2f} s"


# --- T-A3-8 ----------------------------------------------------------------------

@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A3-8: the PDF reader child inherits the API's whole environment "
                   "(DATABASE_URL, JWT_SECRET_KEY, GEMINI_API_KEY, ...) although it needs none")
def test_reader_child_does_not_get_the_api_secrets(monkeypatch):
    for name in ("DATABASE_URL", "JWT_SECRET_KEY", "GEMINI_API_KEY", "HF_TOKEN", "RABBITMQ_URL"):
        monkeypatch.setenv(name, f"retest-marker-{name}")
    dump = (
        "import json, os; print(json.dumps({'text': json.dumps(sorted(os.environ)), "
        "'report': {'page_count': 1, 'text_page_count': 1}}))"
    )
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: [sys.executable, "-c", dump])
    text, _ = asyncio.run(pdf_isolation.extract_pdf_text_isolated(b"%PDF-1.4"))
    leaked = [n for n in json.loads(text)
              if n in {"DATABASE_URL", "JWT_SECRET_KEY", "GEMINI_API_KEY", "HF_TOKEN",
                       "RABBITMQ_URL"}]
    assert leaked == [], f"child process environment holds {leaked}"


# --- T-A3-9 ----------------------------------------------------------------------

@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A3-9: the parent buffers all child output without a cap "
                   "(measured: 1.5 GB of child output raised the API process RSS by 3 GB)")
def test_oversized_child_output_is_cut_off(monkeypatch, tmp_path):
    """A child that writes 200 MB must be stopped long before it finishes writing."""
    done = tmp_path / "finished"
    flood = (
        "import sys\nb = b'x' * (1 << 20)\n"
        "for _ in range(200):\n    sys.stdout.buffer.write(b)\nsys.stdout.flush()\n"
        f"open({str(done)!r}, 'w').close()\n"
    )
    monkeypatch.setattr(settings, "pdf_extract_timeout_seconds", 30)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: [sys.executable, "-c", flood])
    with pytest.raises(PdfExtractionError):
        asyncio.run(pdf_isolation.extract_pdf_text_isolated(b"%PDF-1.4"))
    assert not os.path.exists(done), "the parent read all 200 MB the child wrote"


# --- T-A3-10 ---------------------------------------------------------------------

@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A3-10: the memory cap is per child; 2 workers x 2 children x 1024 MB "
                   "exceeds the backend's 2 GB mem_limit and the kernel may kill an API worker "
                   "instead of a PDF reader")
def test_pdf_reader_is_the_first_process_the_kernel_kills():
    """Under container memory pressure the PDF reader, not the API, must be the OOM victim."""
    import subprocess

    if not os.path.exists("/proc/self/oom_score_adj"):
        pytest.skip("no /proc/self/oom_score_adj (not Linux)")
    code = (
        "from app.services.pdf_worker import apply_limits\n"
        "apply_limits(1024, 10)\n"
        "print(open('/proc/self/oom_score_adj').read().strip())\n"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=pdf_isolation.BACKEND_DIR,
                         capture_output=True, text=True, timeout=60)
    child = int(out.stdout.strip().splitlines()[-1])
    with open("/proc/self/oom_score_adj") as f:
        parent = int(f.read())
    # Relative to the API process (some hosts, e.g. CI runners, start everything at 500).
    assert child == 1000 or child > parent, f"reader {child}, API {parent}"
