"""Retest A3d: regression tests for new defects found while retesting T-A3-11 to T-A3-13.

Each test is a strict expected failure until its defect is fixed; then only the marker is
removed. No real PDF, database or server is needed: the reader child is a short Python command.
"""
import asyncio
import contextvars
import json
import sys
import time

import pytest

from app.core.config import settings
from app.services import pdf_isolation

pytestmark = pytest.mark.unit

ANSWER = json.dumps({"text": "ok", "report": {"page_count": 1, "text_page_count": 1}})
SLOW = [sys.executable, "-c", f"import time; time.sleep(3); print({ANSWER!r})"]
FAST = [sys.executable, "-c", f"print({ANSWER!r})"]


@pytest.fixture(autouse=True)
def _fresh_reader_state():
    pdf_isolation._recent.clear()
    pdf_isolation._per_user.clear()
    pdf_isolation._per_ip.clear()
    yield


# --- T-A3-14 ---------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-A3-14: the express lane's reader-time allowance is per account, so a "
                   "second IP that uses a fresh account for every turn keeps the express lane busy "
                   "while a first IP holds the general slot, and other users get 503")
def test_fresh_accounts_from_one_address_cannot_keep_the_express_lane_busy(monkeypatch):
    """IP A keeps one slow parse in the general slot back to back. IP B sends slow PDFs into the
    express lane and uses a new account for each turn (accounts are cheap: registration allows
    5 per minute per IP and API process), so its reader time never adds up. A third user on its
    own IP uploading every 0.3 s must get through most of the time. Settings are scaled like
    `test_a3_retest2.py` (express box 1 s, slow parse 3 s); do not weaken the assertion."""
    for key, value in dict(pdf_extract_max_parallel=2, pdf_extract_max_per_user=1,
                           pdf_extract_max_per_ip=1, pdf_extract_reserved_slots=1,
                           pdf_extract_express_seconds=1.0, pdf_extract_queue_wait_seconds=0.1,
                           pdf_extract_timeout_seconds=10).items():
        monkeypatch.setattr(settings, key, value)
    is_victim = contextvars.ContextVar("is_victim", default=False)
    monkeypatch.setattr(pdf_isolation, "worker_command", lambda: FAST if is_victim.get() else SLOW)

    async def scenario():
        end = time.monotonic() + 5.0

        async def hold_general():
            while time.monotonic() < end:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id="a", client_ip="198.51.100.1")
                except Exception:  # noqa: BLE001 - a refusal just means "try again"
                    await asyncio.sleep(0.02)

        async def churn_express():
            n = 0
            while time.monotonic() < end:
                n += 1
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id=f"fresh-{n}", client_ip="198.51.100.2")
                except Exception:  # noqa: BLE001
                    await asyncio.sleep(0.02)

        async def victim():
            results = []
            is_victim.set(True)
            await asyncio.sleep(0.5)
            while time.monotonic() < end - 0.3:
                try:
                    await pdf_isolation.extract_pdf_text_isolated(
                        b"%PDF-", user_id="victim", client_ip="192.0.2.1")
                    results.append("ok")
                except pdf_isolation.PdfReaderBusyError as exc:
                    results.append(exc.status_code)
                await asyncio.sleep(0.3)
            return results

        *_, got = await asyncio.gather(hold_general(), churn_express(), victim())
        return got

    got = asyncio.run(scenario())
    assert got.count("ok") * 2 >= len(got), f"victim served {got.count('ok')} of {len(got)}: {got}"
