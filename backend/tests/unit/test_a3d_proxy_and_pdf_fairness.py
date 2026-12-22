"""Ticket A3d: the client IP behind the shipped proxy (T-A3-12), fair PDF reader slots between
accounts (T-A3-11) and the memory budget with uvicorn's own processes (T-A3-13).

No real PDF, database or server is needed: the reader child is replaced by a short Python command.
"""
import asyncio
import contextvars
import json
import re
import sys
import time
from pathlib import Path

import pytest

from app.core.config import (
    API_PROCESS_FOOTPRINT_MB,
    UVICORN_SUPERVISOR_MB,
    Settings,
    settings,
)
from app.services import pdf_isolation

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
SLOW = [sys.executable, "-c", f"import time; time.sleep(3); print({ANSWER!r})"]
FAST = [sys.executable, "-c", f"print({ANSWER!r})"]


# --- T-A3-12: client IP behind the proxy ------------------------------------------------

def _client_seen_by_uvicorn(trusted: str, peer: str, xff: str | None) -> str:
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    seen = {}

    async def app(scope, receive, send):
        seen["client"] = scope["client"][0]

    headers = [(b"x-forwarded-for", xff.encode())] if xff is not None else []

    async def call():
        scope = {"type": "http", "scheme": "http", "client": (peer, 40000), "headers": headers}
        await ProxyHeadersMiddleware(app, trusted_hosts=trusted)(scope, None, None)

    asyncio.run(call())
    return seen["client"]


def test_nginx_replaces_x_forwarded_for_and_never_appends():
    conf = (REPO / "frontend" / "nginx.conf").read_text()
    assert re.search(r"^\s*proxy_set_header\s+X-Forwarded-For\s+\$remote_addr;", conf, re.M)
    assert "$proxy_add_x_forwarded_for" not in re.sub(r"#.*", "", conf)


def test_backend_image_does_not_trust_every_peer_by_default():
    dockerfile = (REPO / "backend" / "Dockerfile").read_text()
    code = "\n".join(line for line in dockerfile.splitlines() if not line.lstrip().startswith("#"))
    assert "'*'" not in code and '"*"' not in code
    assert re.search(r"FORWARDED_ALLOW_IPS=127\.0\.0\.1\b", dockerfile)
    compose = (REPO / "docker-compose.yml").read_text()
    # The defaults are the same as before; the subnet and the proxy address can be overridden
    # together (CC_NETWORK_SUBNET, CC_PROXY_IP) when 172.29.250.0/24 overlaps a host network.
    assert "FORWARDED_ALLOW_IPS: ${FORWARDED_ALLOW_IPS:-${CC_PROXY_IP:-172.29.250.10}}" in compose
    assert "ipv4_address: ${CC_PROXY_IP:-172.29.250.10}" in compose
    assert "subnet: ${CC_NETWORK_SUBNET:-172.29.250.0/24}" in compose


def test_forged_header_from_an_untrusted_peer_is_ignored():
    # Someone who reaches the API directly (not through the proxy) cannot choose their address.
    assert _client_seen_by_uvicorn("172.29.250.10", "198.51.100.7", "203.0.113.99") == "198.51.100.7"


def test_the_proxy_address_set_by_nginx_is_used_and_a_forged_left_entry_is_not():
    proxy = "172.29.250.10"
    assert _client_seen_by_uvicorn(proxy, proxy, "198.51.100.7") == "198.51.100.7"
    # Even if a header with several entries arrives (a second trusted proxy in front of nginx),
    # uvicorn takes the rightmost address it does not trust, never the client-written left one.
    assert _client_seen_by_uvicorn(proxy, proxy, "203.0.113.99, 198.51.100.7") == "198.51.100.7"


def test_trusted_networks_and_lists_are_accepted():
    assert _client_seen_by_uvicorn("127.0.0.1,172.29.250.0/24", "172.29.250.10", "198.51.100.7") == "198.51.100.7"


def test_rate_limiters_key_on_the_address_uvicorn_resolved():
    from starlette.requests import Request

    from app.api.routes.auth import _client_ip

    scope = {"type": "http", "headers": [], "client": ("198.51.100.7", 1), "method": "GET", "path": "/"}
    assert _client_ip(Request(scope)) == "198.51.100.7"
    scope["headers"] = [(b"x-forwarded-for", b"203.0.113.99")]  # uvicorn already consumed it
    assert _client_ip(Request(scope)) == "198.51.100.7"


def test_env_example_documents_forwarded_allow_ips():
    text = (REPO / ".env.example").read_text()
    assert re.search(r"^#?\s*FORWARDED_ALLOW_IPS=", text, re.M)
    assert "T-A3-12" in text or "X-Forwarded-For" in text


# --- T-A3-11: fairness between accounts --------------------------------------------------

@pytest.fixture(autouse=True)
def _fresh_reader_state():
    pdf_isolation._recent.clear()
    pdf_isolation._recent_ip.clear()
    pdf_isolation._shared_seen.clear()
    pdf_isolation._per_user.clear()
    pdf_isolation._per_ip.clear()
    yield


def _settings(monkeypatch, **values):
    base = dict(pdf_extract_max_parallel=2, pdf_extract_max_per_user=1, pdf_extract_max_per_ip=1,
                pdf_extract_reserved_slots=1, pdf_extract_express_seconds=1.0,
                pdf_extract_queue_wait_seconds=0.1, pdf_extract_timeout_seconds=10,
                pdf_extract_quantum_seconds=0.2)
    base.update(values)
    for key, value in base.items():
        monkeypatch.setattr(settings, key, value)


def _attack(monkeypatch, attackers: list[tuple[str, str | None]]) -> list:
    """Each attacker (user, ip) keeps a slow parse running back to back; one other user with its
    own IP uploads a quick PDF every 0.3 s. Returns the victim's results."""
    is_victim = contextvars.ContextVar("is_victim", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: FAST if is_victim.get() else SLOW)

    async def scenario():
        end = time.monotonic() + 4.0

        async def hog(user, ip):
            while time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(b"%PDF-", user_id=user, client_ip=ip)
                except Exception:  # noqa: BLE001 - a refusal just means "try again"
                    await asyncio.sleep(0.05)

        async def victim():
            results = []
            is_victim.set(True)
            await asyncio.sleep(0.3)
            while time.monotonic() < end - 0.3:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id="victim", client_ip="192.0.2.1")
                    results.append("ok")
                except pdf_isolation.PdfReaderBusyError as exc:
                    results.append(exc.status_code)
                await asyncio.sleep(0.3)
            return results

        *_, got = await asyncio.gather(*[hog(u, i) for u, i in attackers], victim())
        return got

    return asyncio.run(scenario())


def test_two_attacker_accounts_from_different_addresses_do_not_starve_a_third_user(monkeypatch):
    _settings(monkeypatch, pdf_extract_queue_wait_seconds=1.0)  # waits for its turn (T-A3-14)
    got = _attack(monkeypatch, [("a", "198.51.100.1"), ("b", "198.51.100.2")])
    assert got.count("ok") * 2 >= len(got), got


def test_four_attacker_accounts_behind_one_address_do_not_starve_a_third_user(monkeypatch):
    _settings(monkeypatch, pdf_extract_queue_wait_seconds=1.0)
    got = _attack(monkeypatch, [(f"acc{i}", "198.51.100.1") for i in range(4)])
    assert got.count("ok") * 2 >= len(got), got


def test_one_address_cannot_run_two_parses_however_many_accounts_it_has(monkeypatch):
    _settings(monkeypatch, pdf_extract_reserved_slots=0, pdf_extract_queue_wait_seconds=0.5)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLOW)

    async def scenario():
        first = asyncio.ensure_future(
            pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a", client_ip="198.51.100.1"))
        await asyncio.sleep(0.3)
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as busy:
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="b", client_ip="198.51.100.1")
        other = await asyncio.wait_for(
            pdf_isolation.extract_pdf_text_isolated(b"x", user_id="c", client_ip="198.51.100.2"), 10)
        await first
        return busy.value, other

    busy, other = asyncio.run(scenario())
    assert busy.status_code == 429 and "network" in busy.message
    assert other[0] == "ok"
    assert pdf_isolation._per_ip == {} and pdf_isolation._per_user == {}


def test_express_lane_stops_a_slow_parse_and_asks_the_user_to_retry(monkeypatch):
    _settings(monkeypatch, pdf_extract_max_parallel=2, pdf_extract_reserved_slots=1,
              pdf_extract_express_seconds=0.5)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLOW)

    async def scenario():
        holder = asyncio.ensure_future(pdf_isolation.extract_pdf_text_isolated(b"x", user_id="a"))
        await asyncio.sleep(0.2)
        started = time.monotonic()
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as busy:  # takes the express lane
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="b")
        took = time.monotonic() - started
        # Nobody else waits, so the lane is free again (D8: work-conserving); the box applies again.
        with pytest.raises(pdf_isolation.PdfReaderBusyError) as again:
            await pdf_isolation.extract_pdf_text_isolated(b"x", user_id="b")
        holder.cancel()
        await asyncio.gather(holder, return_exceptions=True)
        return busy.value, took, again.value

    busy, took, again = asyncio.run(scenario())
    assert busy.status_code == 503 and 0.4 < took < 1.5
    assert again.status_code == 503 and "quick read" in again.message


def test_free_slots_go_to_the_user_served_least_recently(monkeypatch):
    _settings(monkeypatch, pdf_extract_max_parallel=1, pdf_extract_reserved_slots=0,
              pdf_extract_queue_wait_seconds=5, pdf_extract_max_per_ip=5)
    quick = [sys.executable, "-c", f"import time; time.sleep(0.3); print({ANSWER!r})"]
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: quick)
    order = []

    async def parse(user):
        await pdf_isolation.extract_pdf_text_isolated(b"x", user_id=user)
        order.append(user)

    async def scenario():
        await parse("busy-user")  # becomes the most recently served user
        first = asyncio.ensure_future(parse("holder"))
        await asyncio.sleep(0.1)
        again = asyncio.ensure_future(parse("busy-user"))  # asks first ...
        await asyncio.sleep(0.05)
        new = asyncio.ensure_future(parse("new-user"))  # ... but this one was never served
        await asyncio.gather(first, again, new)

    asyncio.run(scenario())
    assert order == ["busy-user", "holder", "new-user", "busy-user"]


def test_slots_and_counts_are_all_given_back(monkeypatch):
    _settings(monkeypatch, pdf_extract_queue_wait_seconds=0.2)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLOW)

    async def scenario():
        tasks = [asyncio.ensure_future(pdf_isolation.extract_pdf_text_isolated(
            b"x", user_id=f"u{i}", client_ip=f"198.51.100.{i}")) for i in range(5)]
        await asyncio.sleep(0.6)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        state = pdf_isolation._state()
        return state.general_busy, state.express_busy, len(state.waiters)

    assert asyncio.run(scenario()) == (0, 0, 0)
    assert pdf_isolation._per_ip == {} and pdf_isolation._per_user == {}


def test_documents_route_passes_the_client_address(monkeypatch):
    text = (REPO / "backend" / "app" / "api" / "routes" / "documents.py").read_text()
    assert "client_ip=request.client.host" in text


# --- T-A3-13: memory budget ----------------------------------------------------------------

def test_memory_budget_has_a_real_margin_and_names_the_supervisor():
    fields = Settings.model_fields
    compose = (REPO / "docker-compose.yml").read_text()
    block = re.search(r"^  backend:\n(.*?)(?=^  \w[\w-]*:\n)", compose, re.S | re.M).group(1)
    limit = int(re.search(r"^\s+mem_limit:\s*(\d+)g", block, re.M).group(1)) * 1024
    workers = int(re.search(r"WEB_CONCURRENCY:-(\d+)", (REPO / "backend" / "Dockerfile").read_text()).group(1))
    budget = (workers * (API_PROCESS_FOOTPRINT_MB + fields["pdf_extract_max_parallel"].default
                         * fields["pdf_extract_memory_mb"].default) + UVICORN_SUPERVISOR_MB)
    assert UVICORN_SUPERVISOR_MB == 28 + 16
    assert budget <= limit
    readme = (REPO / "docs" / "deployment.md").read_text()
    assert f"{budget} MB" in readme, "docs/deployment.md section 12 must state the same worst case"
    assert f"{limit - budget} MB" in readme, "docs/deployment.md must state the real margin"


def test_four_attackers_on_four_addresses_still_leave_the_victim_some_turns(monkeypatch):
    """Residual risk, measured: fresh accounts on different addresses each get one express turn."""
    _settings(monkeypatch, pdf_extract_queue_wait_seconds=1.0)
    got = _attack(monkeypatch, [(f"acc{i}", f"198.51.100.{i}") for i in range(4)])
    assert got.count("ok") >= 1, got
