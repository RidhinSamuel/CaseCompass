"""Tester A3 (documents API hardening): regression tests for defects T-A3-1, T-A3-2, T-A3-6.

Each test is a strict xfail until its defect is fixed; then the marker must be removed.
DB and broker are faked, like in test_documents_create.py.
"""
import asyncio
import io
import time
import uuid
import zlib
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.core.config import settings
from app.db.session import get_db
from app.services.pdf_extract import PdfExtractionError, extract_pdf_text

pytestmark = pytest.mark.unit


def _pdf(objects: list[bytes]) -> bytes:
    """Hand-written PDF from raw objects (numbered from 1), with a correct xref table."""
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode())
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return buf.getvalue()


_PAGE = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 3 0 R "
         b"/Resources << /Font << /F1 5 0 R >> >> >>")
_FONT = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"


def _repeated_kids_pdf(n: int) -> bytes:
    """About 6 bytes per declared page: /Kids lists the same page object n times."""
    content = b"BT /F1 12 Tf 72 712 Td (Hello) Tj ET"
    return _pdf([
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{' '.join(['4 0 R'] * n)}] /Count {n} >>".encode(),
        f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream",
        _PAGE,
        _FONT,
    ])


def _bomb_pdf(inflated_mb: int) -> bytes:
    """One page whose Flate content stream inflates to `inflated_mb` MB of text operators."""
    raw = b"BT /F1 12 Tf 72 712 Td (A) Tj ET\n" * (inflated_mb * 1024 * 1024 // 33)
    comp = zlib.compress(raw, 9)
    return _pdf([
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [4 0 R] /Count 1 >>",
        f"<< /Length {len(comp)} /Filter /FlateDecode >>\nstream\n".encode() + comp + b"\nendstream",
        _PAGE,
        _FONT,
    ])


class _FakeDb:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        pass

    def refresh(self, obj):
        obj.id = uuid.uuid4()
        obj.chunk_count = 0
        obj.created_at = datetime.now(UTC)

    def execute(self, *_a, **_k):
        return SimpleNamespace(one=lambda: (0, 0))


@pytest.fixture()
def api(app, client, monkeypatch):
    db = _FakeDb()

    async def fake_publish(_msg):
        return None

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())
    yield SimpleNamespace(client=client, db=db, mp=monkeypatch)
    app.dependency_overrides.clear()


# --- T-A3-2 ----------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="T-A3-2: doc.page_count raises RuntimeError outside the "
                   "try block in extract_pdf_text, so a malformed page tree is a 500")
def test_malformed_page_tree_is_a_pdf_extraction_error():
    data = _repeated_kids_pdf(1000)
    assert len(data) < 10 * 1024
    with pytest.raises(PdfExtractionError):
        extract_pdf_text(data)


@pytest.mark.xfail(strict=True, reason="T-A3-2: malformed page tree returns 500, not 422")
def test_upload_malformed_page_tree_is_422(app, api):
    from fastapi.testclient import TestClient

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/documents/upload", data={"title": "t"},
                   files={"file": ("a.pdf", _repeated_kids_pdf(1000), "application/pdf")})
    assert r.status_code == 422, r.text
    assert api.db.added == []


# --- T-A3-1 ----------------------------------------------------------------------

async def _loop_gaps_during(app, request):
    """Run `request` against the app on this loop; return (response, seconds, largest loop gap)."""
    gaps: list[float] = []
    done = asyncio.Event()

    async def ticker():
        last = time.perf_counter()
        while not done.is_set():
            await asyncio.sleep(0.01)
            now = time.perf_counter()
            gaps.append(now - last)
            last = now

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=60) as ac:
        tick = asyncio.create_task(ticker())
        t0 = time.perf_counter()
        resp = await request(ac)
        took = time.perf_counter() - t0
        done.set()
        await tick
    return resp, took, max(gaps)


@pytest.mark.xfail(strict=True, reason="T-A3-1: PyMuPDF holds the GIL while inflating one huge "
                   "content stream, so asyncio.to_thread does not keep the event loop free and "
                   "the PDF_EXTRACT_TIMEOUT_SECONDS time box cannot fire on time")
def test_pdf_bomb_neither_freezes_the_loop_nor_outlives_the_time_box(app, api):
    api.mp.setattr(settings, "pdf_extract_timeout_seconds", 0.5)
    bomb = _bomb_pdf(100)  # about 300 KB on disk; measured: about 6 s to read, GIL held
    assert len(bomb) < 1024 * 1024

    def call(ac):
        return ac.post("/api/documents/upload", data={"title": "t"},
                       files={"file": ("b.pdf", bomb, "application/pdf")})

    resp, took, worst_gap = asyncio.run(_loop_gaps_during(app, call))
    measured = f"request took {took:.2f} s (time box 0.5 s), loop stalled {worst_gap:.2f} s"
    assert resp.status_code == 422, resp.text
    assert took < 2.0 and worst_gap < 0.25, measured


# --- T-A3-6 ----------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="T-A3-6: limit messages carry pydantic's 'Value error, ' "
                   "prefix, which the Documents page shows verbatim")
def test_limit_message_has_no_pydantic_prefix(api):
    api.mp.setattr(settings, "max_raw_text_chars", 10)
    r = api.client.post("/api/documents", json={"title": "t", "raw_text": "x" * 11})
    assert r.status_code == 422
    msg = r.json()["detail"][0]["msg"]
    assert not msg.startswith("Value error"), msg
