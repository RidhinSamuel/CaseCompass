"""Route tests for POST /api/documents/upload (DB and RabbitMQ mocked)."""
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import fitz
import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.db.session import get_db


class FakeDb:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    def rollback(self):
        pass

    def commit(self):
        pass

    def execute(self, *_a, **_k):  # the documents-version bump (T-B1-2); nothing to return
        return SimpleNamespace(one=lambda: (0, 0))

    def refresh(self, obj):
        obj.id = uuid.uuid4()
        obj.chunk_count = 0
        obj.created_at = datetime.now(UTC)


def _pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture()
def upload(app, client, monkeypatch):
    db = FakeDb()
    published = []

    async def fake_publish(msg):
        published.append(msg)

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())

    def _post(content: bytes, filename="case.pdf", title="My case", **extra):
        return client.post(
            "/api/documents/upload",
            data={"title": title, **extra},
            files={"file": (filename, content, "application/pdf")},
        )

    _post.db = db
    _post.published = published
    yield _post
    app.dependency_overrides.clear()


@pytest.mark.unit
def test_upload_valid_pdf(upload):
    r = upload(_pdf("Some legal text"), case_id="C-1")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "pending"
    assert body["source_filename"] == "case.pdf"
    assert body["case_id"] == "C-1"
    doc = upload.db.added[0]
    assert "Some legal text" in doc.raw_text
    assert doc.mime_type == "application/pdf"
    assert doc.doc_metadata["page_count"] == 1
    assert body["extraction"]["page_count"] == 1
    assert body["extraction"]["text_page_count"] == 1
    assert body["extraction"]["scanned_pages"] == []
    assert len(upload.published) == 1


@pytest.mark.unit
def test_upload_partly_scanned_pdf_reports_skipped_pages(upload):
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "A digital page of the judgment with real text.")
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 80), False)
    pix.clear_with(230)
    scanned = doc.new_page()
    scanned.insert_image(scanned.rect, pixmap=pix)
    data = doc.tobytes()
    doc.close()

    r = upload(data)
    assert r.status_code == 201, r.text
    report = r.json()["extraction"]
    assert report["page_count"] == 2
    assert report["text_page_count"] == 1
    assert report["scanned_pages"] == [2]


@pytest.mark.unit
def test_upload_non_pdf_content(upload):
    r = upload(b"just plain text", filename="fake.pdf")
    assert r.status_code == 415


@pytest.mark.unit
def test_upload_wrong_extension(upload):
    r = upload(_pdf("x"), filename="case.txt")
    assert r.status_code == 415


@pytest.mark.unit
def test_upload_blank_pdf(upload):
    r = upload(_pdf(""))
    assert r.status_code == 422
    assert "No extractable text" in r.json()["detail"]
    assert not upload.db.added


@pytest.mark.unit
def test_upload_too_large(upload):
    r = upload(b"%PDF-" + b"0" * (10 * 1024 * 1024))
    assert r.status_code == 413


@pytest.mark.unit
def test_create_document_drops_client_supplied_ingest_key(app, client, monkeypatch):
    """The worker owns metadata["ingest"]; a client must not be able to set it (D1)."""
    db = FakeDb()

    async def fake_publish(_msg):
        pass

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())
    try:
        r = client.post(
            "/api/documents",
            json={"title": "t", "raw_text": "x", "metadata": {"ingest": {"attempts": 999}, "k": 1}},
        )
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 201, r.text
    assert db.added[0].doc_metadata == {"k": 1}


@pytest.mark.unit
async def test_save_and_queue_strips_ingest_key_for_every_caller(monkeypatch):
    db = FakeDb()

    async def fake_publish(_msg):
        pass

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    doc = await documents_route._save_and_queue(
        db, SimpleNamespace(id=uuid.uuid4()), title="t", case_id=None, raw_text="x",
        metadata={"ingest": "str", "page_count": 2},
    )
    assert doc.doc_metadata == {"page_count": 2}


@pytest.mark.unit
@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_blank_case_id_is_stored_as_no_case(upload, blank):
    """T-B2-3: an empty or whitespace case id is "no case", not a case named ''."""
    assert upload(_pdf("hello"), case_id=blank).status_code == 201
    assert upload.db.added[-1].case_id is None


@pytest.mark.unit
def test_nul_in_case_id_is_422(upload):
    """T-B2-1: Postgres cannot store NUL; answer 422 before touching the database."""
    assert upload(_pdf("hello"), case_id="a\x00b").status_code == 422
    assert upload.db.added == []
