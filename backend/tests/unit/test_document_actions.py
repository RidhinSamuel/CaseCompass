"""Route tests for deleting and retrying documents (DB and RabbitMQ mocked)."""
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.db.session import get_db

pytestmark = pytest.mark.unit

OWNER = uuid.uuid4()


class FakeDb:
    def __init__(self, docs):
        self.docs = {d.id: d for d in docs}
        self.deleted = []
        self.statements = []

    def execute(self, stmt, *_a, **_k):
        """Records the documents-version bump (and the plain-SQL repair statements)."""
        self.statements.append(str(stmt))
        return SimpleNamespace(rowcount=1)

    def get(self, _model, doc_id, **_kw):
        return self.docs.get(doc_id)

    def delete(self, obj):
        self.deleted.append(obj)
        self.docs.pop(obj.id, None)

    def commit(self):
        pass

    def refresh(self, obj):
        pass


def _doc(status: str, user_id=OWNER):
    return SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        case_id="CASE-1",
        title="A case",
        source_filename="case.pdf",
        status=status,
        chunk_count=0,
        created_at=datetime.now(UTC),
    )


@pytest.fixture()
def setup(app, client, monkeypatch):
    published = []

    async def fake_publish(msg):
        published.append(msg)

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=OWNER)

    def _with(*docs):
        db = FakeDb(docs)
        app.dependency_overrides[get_db] = lambda: db
        return db

    yield client, _with, published
    app.dependency_overrides.clear()


def test_delete_own_document(setup):
    client, with_docs, _ = setup
    doc = _doc("ready")
    db = with_docs(doc)
    resp = client.delete(f"/api/documents/{doc.id}")
    assert resp.status_code == 204
    assert db.deleted == [doc]
    assert len(db.statements) == 1 and "UPDATE users SET docs_version" in db.statements[0]


def test_delete_other_users_document_is_404(setup):
    client, with_docs, _ = setup
    doc = _doc("ready", user_id=uuid.uuid4())
    db = with_docs(doc)
    assert client.delete(f"/api/documents/{doc.id}").status_code == 404
    assert db.deleted == []


def test_delete_missing_document_is_404(setup):
    client, with_docs, _ = setup
    with_docs()
    assert client.delete(f"/api/documents/{uuid.uuid4()}").status_code == 404


def test_retry_failed_document_requeues(setup):
    client, with_docs, published = setup
    doc = _doc("failed")
    db = with_docs(doc)
    resp = client.post(f"/api/documents/{doc.id}/retry")
    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"
    assert len(db.statements) == 1 and "UPDATE users SET docs_version" in db.statements[0]
    assert published == [{"document_id": str(doc.id)}]


@pytest.mark.parametrize("status", ["pending", "processing", "ready"])
def test_retry_non_failed_document_is_409(setup, status):
    client, with_docs, published = setup
    doc = _doc(status)
    with_docs(doc)
    assert client.post(f"/api/documents/{doc.id}/retry").status_code == 409
    assert published == []


def test_retry_other_users_document_is_404(setup):
    client, with_docs, published = setup
    doc = _doc("failed", user_id=uuid.uuid4())
    with_docs(doc)
    assert client.post(f"/api/documents/{doc.id}/retry").status_code == 404
    assert published == []


# --- CC-022 criterion 3: failure reason in the API response ----------------------------

def _real_doc(status, meta):
    from app.models.document import Document

    return Document(
        id=uuid.uuid4(), user_id=OWNER, case_id="C", title="t", source_filename="a.pdf",
        status=status, chunk_count=0, created_at=datetime.now(UTC), doc_metadata=meta,
        raw_text="x",
    )


SECRET = "OperationalError: (psycopg.errors) SELECT * FROM documents at /srv/app/worker.py line 9"


@pytest.mark.parametrize(
    ("code", "expected"),
    [("timeout", "did not finish"), ("corrupt", "could not be read"), ("error", "Processing failed"),
     (None, "Processing failed")],
)
def test_failed_document_returns_short_fixed_reason_not_internals(setup, code, expected):
    client, with_docs, _ = setup
    ingest = {"attempts": 3, "error": SECRET, "exhausted": True}
    if code:
        ingest["code"] = code
    doc = _real_doc("failed", {"ingest": ingest})
    with_docs(doc)

    for body in (client.get(f"/api/documents/{doc.id}").json(),):
        assert expected in body["failure_reason"]
        assert len(body["failure_reason"]) <= 120
        assert "SELECT" not in str(body) and "/srv/app" not in str(body)
        assert "doc_metadata" not in body and "error" not in body


def test_non_failed_document_has_no_failure_reason(setup):
    client, with_docs, _ = setup
    doc = _real_doc("ready", {"ingest": {"attempts": 1, "error": SECRET, "code": "error"}})
    with_docs(doc)
    assert client.get(f"/api/documents/{doc.id}").json()["failure_reason"] is None


@pytest.mark.parametrize("meta", [[1], "x", 5, None, {"ingest": "bad"}])
def test_failure_reason_survives_garbage_metadata(setup, meta):
    client, with_docs, _ = setup
    doc = _real_doc("failed", meta)
    with_docs(doc)
    assert client.get(f"/api/documents/{doc.id}").json()["failure_reason"].startswith("Processing failed")
