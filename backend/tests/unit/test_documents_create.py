"""Documents API hardening, batch A3: CC-010, CC-014, CC-015 (DB and RabbitMQ faked)."""
import asyncio
import sys
import time
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import fitz
import httpx
import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.core.config import settings
from app.db.session import get_db
from app.schemas.document import DocumentCreate
from app.services import pdf_extract, pdf_isolation

pytestmark = pytest.mark.unit


class FakeDb:
    """Records added rows. `commit_delay` blocks like a slow synchronous DB call."""

    def __init__(self, commit_delay: float = 0.0, quota=(0, 0)):
        self.added = []
        self.commit_delay = commit_delay
        self.quota = quota  # (documents, total chars) already stored for the caller

    def add(self, obj):
        self.added.append(obj)

    def rollback(self):
        pass

    def commit(self):
        if self.commit_delay:
            time.sleep(self.commit_delay)

    def refresh(self, obj):
        obj.id = uuid.uuid4()
        obj.chunk_count = 0
        obj.created_at = datetime.now(UTC)

    def execute(self, *_a, **_k):
        count, chars = self.quota
        return SimpleNamespace(one=lambda: (count, chars))


@pytest.fixture()
def api(app, client, monkeypatch):
    db = FakeDb()
    published = []

    async def fake_publish(msg):
        published.append(msg)

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    app.dependency_overrides[get_db] = lambda: db
    user = SimpleNamespace(id=uuid.uuid4())
    app.dependency_overrides[get_current_user] = lambda: user
    yield SimpleNamespace(client=client, db=db, published=published, user=user, mp=monkeypatch)
    app.dependency_overrides.clear()


def _body(**over):
    return {"title": "T", "raw_text": "some text", **over}


def _pdf(pages: int = 1) -> bytes:
    doc = fitz.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"page {i} legal text")
    data = doc.tobytes()
    doc.close()
    return data


# --- CC-010 ---------------------------------------------------------------------

def test_create_valid_payload(api):
    r = api.client.post("/api/documents", json=_body(case_id="C-1"))
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "pending"
    row = api.db.added[0]
    assert row.user_id == api.user.id and row.status == "pending"
    assert api.published == [{"document_id": r.json()["id"]}]


def test_create_broker_outage_still_201(api):
    async def boom(_msg):
        raise ConnectionError("broker down")

    api.mp.setattr(documents_route.rabbitmq, "publish", boom)
    r = api.client.post("/api/documents", json=_body())
    assert r.status_code == 201
    assert r.json()["status"] == "pending"
    assert len(api.db.added) == 1


@pytest.mark.parametrize("bad", [{"title": ""}, {"raw_text": ""}, {"title": None},
                                 {"raw_text": "   \n \t "}])  # blank text: T-U1-6
def test_create_empty_title_or_text_is_422(api, bad):
    r = api.client.post("/api/documents", json=_body(**bad))
    assert r.status_code == 422
    assert api.db.added == [] and api.published == []


# --- CC-014 ---------------------------------------------------------------------

def test_raw_text_over_cap_is_422_and_nothing_stored(api):
    api.mp.setattr(settings, "max_raw_text_chars", 100)
    assert api.client.post("/api/documents", json=_body(raw_text="x" * 100)).status_code == 201
    r = api.client.post("/api/documents", json=_body(raw_text="x" * 101))
    assert r.status_code == 422
    assert "100" in r.text
    assert len(api.db.added) == 1


def test_raw_text_default_cap_is_two_million():
    assert settings.max_raw_text_chars == 2_000_000


def test_metadata_too_large_is_422(api):
    api.mp.setattr(settings, "max_metadata_bytes", 200)
    assert api.client.post("/api/documents", json=_body(metadata={"k": "v"})).status_code == 201
    r = api.client.post("/api/documents", json=_body(metadata={"k": "v" * 300}))
    assert r.status_code == 422


def test_metadata_too_deep_is_422(api):
    deep: dict = {}
    node = deep
    for _ in range(50):
        node["n"] = {}
        node = node["n"]
    r = api.client.post("/api/documents", json=_body(metadata=deep))
    assert r.status_code == 422


def test_metadata_server_set_keys_are_ignored(api):
    meta = {"ingest": {"attempts": 9}, "extraction": {"page_count": 1}, "page_count": 99, "ok": 1}
    r = api.client.post("/api/documents", json=_body(metadata=meta))
    assert r.status_code == 201
    stored = api.db.added[0].doc_metadata
    assert stored == {"ok": 1}


def test_metadata_validator_direct():
    with pytest.raises(ValueError):
        DocumentCreate(title="t", raw_text="x", metadata={"a": float("nan")})


def test_pdf_page_cap_is_422_with_clear_message(api):
    api.mp.setattr(settings, "max_pdf_pages", 3)
    ok = api.client.post("/api/documents/upload", data={"title": "t"},
                         files={"file": ("a.pdf", _pdf(3), "application/pdf")})
    assert ok.status_code == 201, ok.text
    r = api.client.post("/api/documents/upload", data={"title": "t"},
                        files={"file": ("a.pdf", _pdf(4), "application/pdf")})
    assert r.status_code == 422
    assert "3 pages" in r.json()["detail"]
    assert len(api.db.added) == 1


def test_pdf_page_cap_checked_before_text_is_read(monkeypatch):
    monkeypatch.setattr(settings, "max_pdf_pages", 2)
    with pytest.raises(pdf_extract.PdfExtractionError, match="2 pages"):
        pdf_extract.extract_pdf_text(_pdf(3))


def test_pdf_extraction_time_box_is_422(api):
    """A reader that overruns the time box is killed (not left running) and the answer is 422."""
    api.mp.setattr(settings, "pdf_extract_timeout_seconds", 0.3)
    api.mp.setattr(
        pdf_isolation, "worker_command",
        lambda: [sys.executable, "-c", "import os, time; print(os.getpid(), flush=True); time.sleep(30)"],
    )
    spawned = []
    real_exec = asyncio.create_subprocess_exec

    async def spy(*a, **k):
        proc = await real_exec(*a, **k)
        spawned.append(proc)
        return proc

    api.mp.setattr(asyncio, "create_subprocess_exec", spy)
    t0 = time.monotonic()
    r = api.client.post("/api/documents/upload", data={"title": "t"},
                        files={"file": ("a.pdf", _pdf(1), "application/pdf")})
    assert r.status_code == 422
    assert "too long" in r.json()["detail"]
    assert time.monotonic() - t0 < 5
    assert api.db.added == []
    assert spawned and spawned[0].returncode is not None  # the child was killed and reaped


def test_pdf_text_over_char_cap_is_422(api):
    api.mp.setattr(settings, "max_raw_text_chars", 10)
    r = api.client.post("/api/documents/upload", data={"title": "t"},
                        files={"file": ("a.pdf", _pdf(1), "application/pdf")})
    assert r.status_code == 422
    assert api.db.added == []


def test_quota_documents(api):
    api.mp.setattr(settings, "max_documents_per_user", 5)
    api.db.quota = (4, 0)
    assert api.client.post("/api/documents", json=_body()).status_code == 201
    api.db.quota = (5, 0)
    r = api.client.post("/api/documents", json=_body())
    assert r.status_code == 409
    assert "5 documents" in r.json()["detail"]
    assert len(api.db.added) == 1


def test_quota_total_chars(api):
    api.mp.setattr(settings, "max_total_chars_per_user", 1000)
    api.db.quota = (1, 990)
    assert api.client.post("/api/documents", json=_body(raw_text="x" * 10)).status_code == 201
    api.db.quota = (1, 991)
    assert api.client.post("/api/documents", json=_body(raw_text="x" * 10)).status_code == 409


def test_quota_off_by_default_and_no_query(api):
    assert settings.max_documents_per_user == 0 and settings.max_total_chars_per_user == 0
    seen = []
    api.db.execute = lambda stmt, *_a, **_k: seen.append(str(stmt))  # a quota query would show
    assert api.client.post("/api/documents", json=_body()).status_code == 201
    assert len(seen) == 1 and "UPDATE users SET docs_version" in seen[0]  # only the bump


def test_quota_applies_to_upload_too(api):
    api.mp.setattr(settings, "max_documents_per_user", 1)
    api.db.quota = (1, 0)
    r = api.client.post("/api/documents/upload", data={"title": "t"},
                        files={"file": ("a.pdf", _pdf(1), "application/pdf")})
    assert r.status_code == 409


def test_case_id_max_128_on_every_route(api):
    long = "c" * 129
    assert api.client.post("/api/documents", json=_body(case_id=long)).status_code == 422
    r = api.client.post("/api/documents/upload", data={"title": "t", "case_id": long},
                        files={"file": ("a.pdf", _pdf(1), "application/pdf")})
    assert r.status_code == 422
    r = api.client.post("/api/search", json={"query": "q", "case_id": long})
    assert r.status_code == 422
    assert api.client.post("/api/documents", json=_body(case_id="c" * 128)).status_code == 201


# --- CC-015 ---------------------------------------------------------------------

async def _health_latency_during(app, method_call):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        slow = asyncio.create_task(method_call(ac))
        await asyncio.sleep(0.2)  # the slow request is now inside its blocked DB call
        t0 = time.monotonic()
        health = await ac.get("/health")
        latency = time.monotonic() - t0
        slow_resp = await slow
    return health, latency, slow_resp


def test_create_does_not_block_event_loop(app, api):
    api.db.commit_delay = 1.0
    health, latency, slow = asyncio.run(
        _health_latency_during(app, lambda ac: ac.post("/api/documents", json=_body()))
    )
    assert slow.status_code == 201
    assert health.status_code == 200
    assert latency < 0.2, f"/health took {latency:.3f}s while a DB call blocked"


def test_upload_does_not_block_event_loop(app, api):
    api.db.commit_delay = 1.0

    def call(ac):
        return ac.post("/api/documents/upload", data={"title": "t"},
                       files={"file": ("a.pdf", _pdf(1), "application/pdf")})

    health, latency, slow = asyncio.run(_health_latency_during(app, call))
    assert slow.status_code == 201
    assert latency < 0.2, f"/health took {latency:.3f}s while a DB call blocked"


def test_retry_does_not_block_event_loop(app, api):
    api.db.commit_delay = 1.0
    doc = SimpleNamespace(id=uuid.uuid4(), user_id=api.user.id, status="failed",
                          case_id=None, title="t", source_filename=None, chunk_count=0,
                          created_at=datetime.now(UTC), extraction=None, failure_reason=None)
    api.db.get = lambda _m, _i, **_k: doc
    health, latency, slow = asyncio.run(
        _health_latency_during(app, lambda ac: ac.post(f"/api/documents/{doc.id}/retry"))
    )
    assert slow.status_code == 200, slow.text
    assert doc.status == "pending"
    assert latency < 0.2
