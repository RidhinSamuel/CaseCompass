"""D8 / T-A3-14, functional: the upload route under a flood from 16 addresses (ASGI, stand-in reader).

Each attacker is its own account on its own client address and re-sends the hostile (slow) file
back to back; a victim on another address uploads a quick PDF every 0.4 s. The victim must get
`201` for at least 80% of its uploads (queued, not refused) within the queue wait.
"""
import asyncio
import contextvars
import json
import sys
import time
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from fastapi import Request

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.core.config import settings
from app.db.session import get_db
from app.services import pdf_isolation

pytestmark = pytest.mark.functional

ANSWER = json.dumps({"text": "Some pleading text.", "report": {"page_count": 1, "text_page_count": 1}})
SLOW = [sys.executable, "-c", f"import time; time.sleep(3); print({ANSWER!r})"]
FAST = [sys.executable, "-c", f"print({ANSWER!r})"]


class _FakeDb:
    def add(self, obj):
        pass

    def rollback(self):
        pass

    def commit(self):
        pass

    def refresh(self, obj):
        obj.id = uuid.uuid4()
        obj.chunk_count = 0
        obj.created_at = datetime.now(UTC)

    def execute(self, *_a, **_k):
        return SimpleNamespace(one=lambda: (0, 0))


def test_a_victim_still_uploads_while_sixteen_addresses_flood_the_reader(app, monkeypatch):
    for table in (pdf_isolation._recent, pdf_isolation._recent_ip, pdf_isolation._shared_seen,
                  pdf_isolation._per_user, pdf_isolation._per_ip):
        table.clear()
    for key, value in dict(pdf_extract_max_parallel=2, pdf_extract_reserved_slots=1,
                           pdf_extract_express_seconds=1.0, pdf_extract_quantum_seconds=0.2,
                           pdf_extract_queue_wait_seconds=1.5, pdf_extract_timeout_seconds=10).items():
        monkeypatch.setattr(settings, key, value)
    is_victim = contextvars.ContextVar("is_victim", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: FAST if is_victim.get() else SLOW)

    async def fake_publish(_msg):
        return None

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)

    def who(request: Request):  # the account is named by a test header
        return SimpleNamespace(id=uuid.uuid5(uuid.NAMESPACE_DNS, request.headers["x-test-user"]))

    app.dependency_overrides[get_db] = lambda: _FakeDb()
    app.dependency_overrides[get_current_user] = who

    def api(ip):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False, client=(ip, 1234))
        return httpx.AsyncClient(transport=transport, base_url="http://test", timeout=60)

    async def post(ac, user):
        return await ac.post("/api/documents/upload", headers={"x-test-user": user},
                             data={"title": "t"}, files={"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")})

    async def scenario():
        end = time.monotonic() + 8.0

        async def hog(n):
            async with api(f"198.51.100.{n}") as ac:
                while time.monotonic() < end:
                    r = await post(ac, f"att{n}")
                    if r.status_code in (429, 503):
                        await asyncio.sleep(0.05)

        async def victim():
            codes = []
            is_victim.set(True)
            await asyncio.sleep(0.5)
            async with api("192.0.2.1") as ac:
                while time.monotonic() < end - 1.5:
                    codes.append((await post(ac, "victim")).status_code)
                    await asyncio.sleep(0.4)
            return codes

        *_, got = await asyncio.gather(*[hog(n) for n in range(1, 17)], victim())
        return got

    try:
        got = asyncio.run(scenario())
    finally:
        app.dependency_overrides.clear()
    assert len(got) >= 3 and got.count(201) * 10 >= len(got) * 8, got
