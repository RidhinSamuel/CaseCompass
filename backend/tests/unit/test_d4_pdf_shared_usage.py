"""D4 / T-A3-14: the express-lane reader time is charged per client IP and shared through Redis."""
import asyncio
import json
import sys
import time

import pytest

from app.core.config import settings
from app.core.redis_client import redis_gate
from app.services import pdf_isolation
from tests.redis_support import DeadRedis, fake_client

pytestmark = pytest.mark.unit

ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
SLOW = [sys.executable, "-c", f"import time; time.sleep(0.4); print({ANSWER!r})"]


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    for table in (pdf_isolation._recent, pdf_isolation._recent_ip, pdf_isolation._shared_seen,
                  pdf_isolation._per_user, pdf_isolation._per_ip):
        table.clear()
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: SLOW)
    monkeypatch.setattr(settings, "pdf_extract_express_seconds", 1.0)
    yield
    redis_gate.reset()


async def _parse(user, ip):
    await pdf_isolation.extract_pdf_text_isolated(b"%PDF-", user_id=user, client_ip=ip)
    await asyncio.gather(*list(pdf_isolation._background))


def _forget_this_process():
    pdf_isolation._recent.clear()
    pdf_isolation._recent_ip.clear()
    pdf_isolation._shared_seen.clear()


def test_time_is_charged_to_the_ip_as_well_as_the_account():
    asyncio.run(_parse("alice", "203.0.113.5"))
    now = time.monotonic()
    assert pdf_isolation._used_seconds("alice", now) >= 0.3
    assert pdf_isolation._used_seconds("fresh-account", now, "203.0.113.5") >= 0.3
    assert pdf_isolation._used_seconds("fresh-account", now, "203.0.113.9") == 0.0


def test_a_second_process_sees_the_usage_through_redis():
    redis_gate.use_client(fake_client())

    async def scenario():
        await _parse("alice", "203.0.113.5")
        _forget_this_process()  # another API process: no local counts
        assert pdf_isolation._used_seconds("bob", time.monotonic(), "203.0.113.5") == 0.0
        await pdf_isolation._load_shared("bob", "203.0.113.5")
        return pdf_isolation._used_seconds("bob", time.monotonic(), "203.0.113.5")

    assert asyncio.run(scenario()) >= 0.3
    keys = redis_gate.call(lambda c: c.keys("*pdfr*"))
    assert len(keys) == 2 and all("203.0.113.5" not in k and "alice" not in k for k in keys)
    assert all(redis_gate.call(lambda c, k=k: c.ttl(k)) > 0 for k in keys)


def test_without_redis_each_process_counts_alone():
    redis_gate.use_client(DeadRedis())

    async def scenario():
        await _parse("alice", "203.0.113.5")  # must not raise although Redis is down
        _forget_this_process()
        await pdf_isolation._load_shared("bob", "203.0.113.5")
        return pdf_isolation._used_seconds("bob", time.monotonic(), "203.0.113.5")

    assert asyncio.run(scenario()) == 0.0


def test_no_redis_configured_makes_no_thread_hop(monkeypatch):
    redis_gate.reset()
    monkeypatch.setattr(settings, "redis_url", "")
    assert pdf_isolation._shared_usable() is False
