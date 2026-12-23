"""Retest A3 (second round): regression tests for new defects T-A3-11, T-A3-12, T-A3-13.

Each test is a strict expected failure until its defect is fixed; then only the marker is
removed. No real PDF, database or server is needed.
"""
import asyncio
import contextvars
import json
import re
import sys
import time
from pathlib import Path

import pytest

from app.core.config import API_PROCESS_FOOTPRINT_MB, Settings, settings
from app.services import pdf_isolation

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]


# --- T-A3-11 ---------------------------------------------------------------------------

def test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader(monkeypatch):
    """Two users each keep one slow parse running back to back (as a script re-submitting a
    PDF that takes the whole time box would). A third user uploading every 0.3 s must get
    through most of the time. If the fix adds a setting (for example a per-user budget of
    reader seconds), set it here to a value that scales with these short times; do not weaken
    the assertion."""
    monkeypatch.setattr(settings, "pdf_extract_max_parallel", 2)
    monkeypatch.setattr(settings, "pdf_extract_max_per_user", 1)
    monkeypatch.setattr(settings, "pdf_extract_queue_wait_seconds", 1.0)  # a turn, not a refusal (D8)
    monkeypatch.setattr(settings, "pdf_extract_quantum_seconds", 0.2)
    monkeypatch.setattr(settings, "pdf_extract_timeout_seconds", 10)
    # T-A3-11 fix: the express lane stops a parse after this many seconds (default 8 s, scaled to this
    # test); D8: a waiter that used less reader time takes the lane over after the quantum.
    monkeypatch.setattr(settings, "pdf_extract_express_seconds", 1.0)
    answer = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
    slow = [sys.executable, "-c", f"import time; time.sleep(3); print({answer!r})"]
    fast = [sys.executable, "-c", f"print({answer!r})"]
    is_victim = contextvars.ContextVar("is_victim", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: fast if is_victim.get() else slow)

    async def scenario():
        end = time.monotonic() + 4.0

        async def hog(user):
            while time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(b"%PDF-", user_id=user)
                except Exception:  # noqa: BLE001 - a refusal just means "try again"
                    await asyncio.sleep(0.05)

        async def victim():
            results = []
            is_victim.set(True)  # this task's context only: its own parse is quick
            await asyncio.sleep(0.3)
            while time.monotonic() < end - 0.3:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(b"%PDF-", user_id="victim")
                    results.append("ok")
                except pdf_isolation.PdfReaderBusyError as exc:
                    results.append(exc.status_code)
                await asyncio.sleep(0.3)
            return results

        *_, got = await asyncio.gather(hog("hog-a"), hog("hog-b"), victim())
        return got

    got = asyncio.run(scenario())
    served = got.count("ok")
    assert served * 2 >= len(got), f"victim served {served} of {len(got)} times: {got}"


# --- T-A3-12 ---------------------------------------------------------------------------

def _nginx_x_forwarded_for(conf: str, forged: str, peer: str) -> str:
    """The X-Forwarded-For value the shipped nginx config sends upstream."""
    m = re.search(r"proxy_set_header\s+X-Forwarded-For\s+(\S+);", conf)
    assert m, "nginx.conf no longer sets X-Forwarded-For; update this test"
    value = m.group(1)
    if value == "$proxy_add_x_forwarded_for":  # appends: client header + ", " + peer
        return f"{forged}, {peer}"
    if value == "$remote_addr":
        return peer
    raise AssertionError(f"unknown X-Forwarded-For value {value!r}; update this test")


def _trusted_proxy_and_peer() -> tuple[str, str]:
    """The peers the shipped backend trusts and the address of the shipped nginx container.

    The Dockerfile sets the default `FORWARDED_ALLOW_IPS` (and passes it to uvicorn); the compose
    file overrides it for the backend with the frontend's fixed address.
    """
    dockerfile = (REPO / "backend" / "Dockerfile").read_text()
    compose = (REPO / "docker-compose.yml").read_text()
    # Compose variables with a default (CC_PROXY_IP, CC_NETWORK_SUBNET) are read at their default.
    compose = re.sub(r"\$\{CC_[A-Z_]+:-([^}]+)\}", r"\1", compose)
    assert '--forwarded-allow-ips=\\"$FORWARDED_ALLOW_IPS\\"' in dockerfile  # not a literal '*'
    trusted = re.search(r"FORWARDED_ALLOW_IPS=(\S+)", dockerfile).group(1)
    override = re.search(r"^\s+FORWARDED_ALLOW_IPS:\s*\$\{FORWARDED_ALLOW_IPS:-([^}]+)\}", compose, re.M)
    if override:
        trusted = override.group(1)
    front = re.search(r"^  frontend:\n(.*?)(?=^\S)", compose, re.S | re.M).group(1)
    peer = re.search(r"ipv4_address:\s*(\S+)", front).group(1)
    return trusted, peer


def test_client_ip_behind_the_shipped_nginx_cannot_be_forged():
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    trusted, nginx_peer = _trusted_proxy_and_peer()  # the shipped nginx container on the compose net
    conf = (REPO / "frontend" / "nginx.conf").read_text()
    real_client = "198.51.100.7"
    # nginx sees the real client as $remote_addr; uvicorn sees nginx as the TCP peer.
    xff = _nginx_x_forwarded_for(conf, forged="203.0.113.99", peer=real_client)
    seen = {}

    async def app(scope, receive, send):
        seen["client"] = scope["client"][0]

    async def call():
        scope = {"type": "http", "scheme": "http", "client": (nginx_peer, 40000),
                 "headers": [(b"x-forwarded-for", xff.encode())]}
        await ProxyHeadersMiddleware(app, trusted_hosts=trusted)(scope, None, None)

    asyncio.run(call())
    assert seen["client"] == real_client, f"rate limits would key on {seen['client']!r}"


# --- T-A3-13 ---------------------------------------------------------------------------

# Measured on uvicorn 0.52 with `--workers 2` (retest A3, second round): the supervisor process
# 28 MB and the multiprocessing resource tracker 16 MB resident, besides the two workers.
UVICORN_SUPERVISOR_MB = 44


def test_memory_budget_counts_every_process_in_the_backend_container():
    compose = (REPO / "docker-compose.yml").read_text()
    block = re.search(r"^  backend:\n(.*?)(?=^  \w[\w-]*:\n)", compose, re.S | re.M).group(1)
    size, unit = re.search(r"^\s+mem_limit:\s*(\d+)([gm])", block, re.M).groups()
    limit = int(size) * (1024 if unit == "g" else 1)
    dockerfile = (REPO / "backend" / "Dockerfile").read_text()
    workers = int(re.search(r"WEB_CONCURRENCY:-(\d+)", dockerfile).group(1))
    fields = Settings.model_fields
    budget = (workers * (API_PROCESS_FOOTPRINT_MB + fields["pdf_extract_max_parallel"].default
                         * fields["pdf_extract_memory_mb"].default)
              + UVICORN_SUPERVISOR_MB)
    assert budget <= limit, f"{budget} MB > {limit} MB"
