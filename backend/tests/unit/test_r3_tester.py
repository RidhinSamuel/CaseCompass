"""Independent retester R3 (D11 and D9 retests): new defects T-R3-1, T-R3-2, T-R3-3 and T-R3-5 as
strict xfail tests (they fail today; remove the marker when the defect is fixed).
T-R3-4 (case-filter labels) is a frontend test: frontend/tests/R3.tester.test.tsx."""
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest

from app.core.logging import redact_secrets
from app.schemas.document import DocumentCreate
from tests.unit.test_d5_hygiene import user_path_hits

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]


# --- T-R3-1: the user-path scan treats any file with a NUL byte as binary --------------------

@pytest.mark.xfail(strict=True, reason="T-R3-1: UTF-16 without a BOM contains NUL bytes and is skipped as binary")
@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_user_path_scan_sees_utf16_without_bom(tmp_path, encoding):
    (tmp_path / "x.txt").write_bytes("see C:/Users/bob/x.exe".encode(encoding))
    assert user_path_hits(["x.txt"], tmp_path) == ["x.txt:1"]


@pytest.mark.xfail(strict=True, reason="T-R3-1: one stray NUL byte hides a text file from the scan")
def test_user_path_scan_sees_a_path_in_a_text_file_with_a_stray_nul(tmp_path):
    (tmp_path / "x.txt").write_bytes(b"line one\0\nsee C:/Users/bob/x.exe\n")
    assert user_path_hits(["x.txt"], tmp_path) == ["x.txt:2"]


# --- T-R3-2: the app's own cookies are not masked, although the docs say cookie tokens are ----

@pytest.mark.xfail(strict=True, reason="T-R3-2: cc_access / cc_refresh values are written as they are")
@pytest.mark.parametrize("line", [
    "Cookie: cc_access=eyJhbGciOi.eyJzdWIiOiIx.sigpart; cc_refresh=S3cr3tVALUE9",
    "Set-Cookie: cc_refresh=S3cr3tVALUE9; Path=/api/auth; HttpOnly",
])
def test_redaction_masks_the_apps_session_cookies(line):
    out = redact_secrets(line)
    assert "S3cr3tVALUE9" not in out and "sigpart" not in out


# --- T-R3-3: raw_text of zero-width characters only is accepted ------------------------------

@pytest.mark.xfail(strict=True, reason="T-R3-3: str.strip() does not remove zero-width characters")
@pytest.mark.parametrize("text", ["\u200b", "\ufeff", "\u200d\u200d", "\u00ad"])
def test_invisible_only_raw_text_is_refused(text):
    with pytest.raises(ValueError):
        DocumentCreate(title="t", raw_text=text)


# --- T-R3-5: Ctrl-C / SIGTERM during certbot leaves the placeholder aside --------------------

@pytest.mark.xfail(strict=True, reason="T-R3-5: only an ERR trap restores the placeholder, not INT or TERM")
def test_bootstrap_restores_the_placeholder_when_interrupted(tmp_path):
    certs = tmp_path / "certs"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "docker"
    stub.write_text('#!/bin/sh\ncase "$*" in *certbot*) sleep 30;; esac\nexit 0\n')
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "DOMAIN": "example.org",
           "ACME_EMAIL": "a@example.org", "CERTS_DIR": str(certs), "ENV_FILE": "/dev/null"}
    proc = subprocess.Popen(["bash", str(ROOT / "scripts" / "tls_bootstrap.sh")], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        for _ in range(100):  # wait until certbot is "running": the placeholder has been moved aside
            if (certs / "placeholder-example.org").exists():
                break
            time.sleep(0.1)
        os.killpg(proc.pid, signal.SIGINT)
        proc.wait(timeout=20)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
    assert (certs / "live" / "example.org" / "fullchain.pem").exists()


# --- T-R3-6: a hostile file of many cheap pages defeats the express-lane quantum (fixed) -------
# Fix: the grace needs the file to finish inside the express box at its page rate (
# `_Progress.finishes_within`); the stand-in below announces 350 pages at 10 ms = 3.5 s > the 2 s box.
# The progress grace (T-D8-3) gives a parse that finishes a page every few milliseconds a turn of up
# to PDF_EXTRACT_EXPRESS_SECONDS / 2 ahead of the lightest waiter, so 16 addresses that send such a file
# keep the lane and a one-page upload waits out the queue limit. Real run (uvicorn, 2 workers, Redis,
# 400 pages sharing one 0.5 MB content stream, 12 to 15 s to read): victim 201 of attempts 0/2 and
# 2/2 (median 15 s), against 12/12 to 13/13 (median 0.7 s) for the one-page hostile file with the
# same 16 addresses. Scaled stand-in below: the "pages" arrive every 10 ms for 3.5 s.
import asyncio  # noqa: E402
import contextvars  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.redis_client import redis_gate  # noqa: E402
from app.services import pdf_isolation  # noqa: E402

_ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
_MANY_PAGES = [sys.executable, "-c",
               "import time\nprint('N 350', flush=True)\nfor _ in range(350):\n time.sleep(0.01); print('P', flush=True)\n"
               f"print({_ANSWER!r})"]
_QUICK = [sys.executable, "-c", f"print({_ANSWER!r})"]


def test_one_page_upload_is_served_while_16_addresses_send_a_many_cheap_pages_file(monkeypatch):
    for table in (pdf_isolation._recent, pdf_isolation._recent_ip, pdf_isolation._shared_seen,
                  pdf_isolation._per_user, pdf_isolation._per_ip):
        table.clear()
    for key, value in dict(pdf_extract_max_parallel=2, pdf_extract_reserved_slots=1,
                           pdf_extract_max_per_user=1, pdf_extract_max_per_ip=1,
                           pdf_extract_express_seconds=2.0, pdf_extract_quantum_seconds=0.25,
                           pdf_extract_queue_wait_seconds=3.75, pdf_extract_timeout_seconds=10).items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(pdf_isolation, "FAIR_WINDOW_SECONDS", 15.0)
    quick = contextvars.ContextVar("quick", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: _QUICK if quick.get() else _MANY_PAGES)

    async def scenario():
        end = time.monotonic() + 12.0
        stop = asyncio.Event()

        async def hog(n):
            while not stop.is_set() and time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id=f"att{n}", client_ip=f"198.51.100.{n}")
                except Exception:  # noqa: BLE001 - a refusal just means "try again"
                    await asyncio.sleep(0.05)

        async def victim():
            quick.set(True)
            await asyncio.sleep(1.0)
            served = []
            while time.monotonic() < end - 1.0:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id="honest", client_ip="192.0.2.1")
                    served.append(time.monotonic())
                except pdf_isolation.PdfReaderBusyError:
                    pass
                await asyncio.sleep(0.125)
            stop.set()
            return served

        *_, served = await asyncio.gather(*[hog(n) for n in range(1, 17)], victim())
        return served

    try:
        served = asyncio.run(scenario())
    finally:
        redis_gate.reset()
    # with the one-page flood the victim is served about every 0.25 s; demand at least 10 turns in 10 s
    assert len(served) >= 10, f"served {len(served)} times in 10 s"
