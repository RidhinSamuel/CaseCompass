"""Independent retester R4 (retest of D13 and of the D8 fix batch 2): new defects T-R4-1 to T-R4-3 as
strict xfail tests (they fail today; remove the marker when the defect is fixed). T-R4-4 (the e2e
logout race) is documented in docs/test-evidence/R4/README.md and has no unit test."""
import contextlib
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest

from app.schemas.document import DocumentCreate

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]


# --- T-R4-1: raw_text of control characters only (category Cc, not whitespace) is accepted ----

@pytest.mark.parametrize("text", ["\x01\x02\x03", "\x7f", "\x85\x9f", "\x01\u200b"])
def test_control_character_only_raw_text_is_refused(text):
    with pytest.raises(ValueError):
        DocumentCreate(title="t", raw_text=text)


# --- T-R4-2 / T-R4-3: tls_bootstrap.sh with a stub `docker` ------------------------------------

def _run_bootstrap(tmp_path, sig, group, certbot_writes_cert_after=None):
    certs = tmp_path / "certs"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    if certbot_writes_cert_after:
        live = certs / "live" / "example.org"
        body = (f"sleep {certbot_writes_cert_after}; mkdir -p {live}; echo REAL > {live}/fullchain.pem; "
                f"echo REALKEY > {live}/privkey.pem")
    else:
        body = "sleep 30"
    stub = bin_dir / "docker"
    stub.write_text(f'#!/bin/sh\ncase "$*" in *certbot*) {body};; esac\nexit 0\n')
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "DOMAIN": "example.org",
           "ACME_EMAIL": "a@example.org", "CERTS_DIR": str(certs), "ENV_FILE": "/dev/null"}
    proc = subprocess.Popen(["bash", str(ROOT / "scripts" / "tls_bootstrap.sh")], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        for _ in range(100):  # certbot is "running" once the placeholder has been moved aside
            if (certs / "placeholder-example.org").exists():
                break
            time.sleep(0.1)
        time.sleep(0.5)
        (os.killpg if group else os.kill)(proc.pid, sig)
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=20)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
    return certs / "live" / "example.org" / "fullchain.pem"


def test_bootstrap_restores_the_placeholder_on_sighup(tmp_path):
    assert _run_bootstrap(tmp_path, signal.SIGHUP, group=True).exists()


def test_bootstrap_keeps_a_certificate_issued_before_the_trap_ran(tmp_path):
    # SIGTERM reaches the script only; bash runs the trap when the foreground command ends, and
    # by then certbot has written the real certificate into live/<DOMAIN>.
    cert = _run_bootstrap(tmp_path, signal.SIGTERM, group=False, certbot_writes_cert_after=3)
    assert cert.exists() and cert.read_text().startswith("REAL")


@pytest.mark.parametrize("case_id", ["\x01\x02", "\x7f", "\x85\x9f"])
def test_control_character_only_case_id_is_not_stored(case_id):
    doc = DocumentCreate(title="t", raw_text="hello", case_id=case_id)
    assert doc.case_id is None or doc.case_id.strip("\x01\x02\x7f\x85\x9f") != ""


# --- T-R4-6: the projected-finish rule (T-R3-6 fix) is beaten by a file that starts fast ----------
# Stand-in for a file of 3 cheap pages followed by 3 pages of 0.42 s each (scaled 1/4 of the real
# `v1.pdf` of docs/test-evidence/R4: 3 cheap pages + 3 pages of 1.7 s, 5 s in all, against the 8 s box).
# The page rate is measured from the FIRST page, so the instant first pages make every later check
# project a finish inside the box and each turn keeps the lane up to box/2 ahead of the lightest waiter.
import asyncio  # noqa: E402
import contextvars  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.redis_client import redis_gate  # noqa: E402
from app.services import pdf_isolation  # noqa: E402

_ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
_SLOW_TAIL = [sys.executable, "-c",
              "import time\nprint('N 6', flush=True)\nfor i in range(6):\n time.sleep(0 if i < 3 else 0.42); print('P', flush=True)\n"
              f"print({_ANSWER!r})"]
_QUICK = [sys.executable, "-c", f"print({_ANSWER!r})"]


@pytest.mark.xfail(strict=True, reason="T-R4-6: 32 addresses sending a 3-cheap-pages-then-slow file starve a one-page upload")
def test_one_page_upload_is_served_while_32_addresses_send_a_fast_start_slow_tail_file(monkeypatch):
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
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: _QUICK if quick.get() else _SLOW_TAIL)

    async def scenario():
        end = time.monotonic() + 12.0
        stop = asyncio.Event()

        async def hog(n):
            while not stop.is_set() and time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id=f"att{n}", client_ip=f"198.51.100.{n}")
                except Exception:  # noqa: BLE001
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

        *_, served = await asyncio.gather(*[hog(n) for n in range(1, 33)], victim())
        return served

    try:
        served = asyncio.run(scenario())
    finally:
        redis_gate.reset()
    assert len(served) >= 6, f"served {len(served)} times in 10 s"


# --- T-R4-7 (c): more secret forms -----------------------------------------------------------
from app.core.logging import redact_secrets  # noqa: E402


@pytest.mark.parametrize("text", [
    "Cookie: session=S3cr3tVALUE9; theme=dark",
    "Set-Cookie: session=S3cr3tVALUE9; Path=/; HttpOnly",
    'Authorization: Digest username="bob",\r\n    response="S3cr3tVALUE9"',
    "GET /x?a=1&cc_refresh%3DS3cr3tVALUE9&b=2",
])
def test_more_secret_forms_are_masked(text):
    assert "S3cr3tVALUE9" not in redact_secrets(text)


def test_hygiene_scan_reads_a_text_file_that_starts_with_pdf_magic(tmp_path):
    from tests.unit.test_d5_hygiene import user_path_hits
    (tmp_path / "x.txt").write_bytes(b"%PDF-1.4 notes\nsee C:/Users/bob/x.exe\n")
    assert user_path_hits(["x.txt"], tmp_path) == ["x.txt:2"]
    (tmp_path / "y.bin").write_bytes(b"%PDF-1.4\n\x00\x01C:/Users/bob\n")
    assert user_path_hits(["y.bin"], tmp_path) == []  # a real binary stays skipped


@pytest.mark.parametrize("name", ["id_dsa", "a.jks", "k.p8", ".netrc", "a.keystore", "a.ppk", "a.der", "a.cer",
                                  "a.csr", "prod.env", "secrets.json", "credentials.json", "K.JKS"])
def test_more_secret_file_names_are_git_ignored(name):
    assert subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT).returncode == 0
