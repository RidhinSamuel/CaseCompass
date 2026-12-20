"""Developer tests for the A3 tester fixes (T-A3-3, -4, -5, -6) that need no database."""
import unicodedata
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.core.config import settings
from app.core.text_safety import has_nul, reject_nul, reject_nul_deep
from app.db.session import engine, get_db
from app.schemas.document import DocumentCreate, SearchRequest
from app.schemas.user import UserCreate, normalise_email

pytestmark = pytest.mark.unit


# --- T-A3-3: NUL ------------------------------------------------------------------

def test_reject_nul_helpers():
    assert reject_nul(None, "f") is None and reject_nul("ok", "f") == "ok"
    assert has_nul("a\x00") and not has_nul("a")
    with pytest.raises(ValueError, match="f must not contain the NUL"):
        reject_nul("a\x00", "f")
    assert reject_nul_deep({"a": [1, {"b": "ok"}]}, "m") == {"a": [1, {"b": "ok"}]}
    for bad in ({"k\x00": 1}, {"k": "v\x00"}, {"k": ["x", {"z": "\x00"}]}, ["\x00"]):
        with pytest.raises(ValueError, match="NUL"):
            reject_nul_deep(bad, "metadata")


@pytest.mark.parametrize("kw", [
    {"title": "t\x00"}, {"case_id": "c\x00"}, {"raw_text": "a\x00b"},
    {"metadata": {"k": "v\x00"}}, {"metadata": {"k\x00": 1}},
])
def test_document_create_rejects_nul(kw):
    body = {"title": "t", "raw_text": "x", **kw}
    with pytest.raises(ValueError, match="NUL"):
        DocumentCreate(**body)


def test_search_and_register_reject_nul():
    with pytest.raises(ValueError, match="NUL"):
        SearchRequest(query="a\x00")
    with pytest.raises(ValueError, match="NUL"):
        SearchRequest(query="a", case_id="c\x00")
    with pytest.raises(ValueError, match="NUL"):
        UserCreate(email="a@example.com", password="supersecret", full_name="a\x00b")
    with pytest.raises(ValueError):
        UserCreate(email="a\x00@example.com", password="supersecret")


class _FakeDb:
    def __init__(self):
        self.added = []
        self.statements = []

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        pass

    def refresh(self, obj):
        obj.id = uuid.uuid4()
        obj.chunk_count = 0
        obj.created_at = datetime.now(UTC)

    def execute(self, stmt, *_a, **_k):
        self.statements.append(stmt)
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


def _pdf_bytes():
    import fitz

    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "hello")
    return doc.tobytes()


def test_api_422_for_nul_never_echoes_the_text(api):
    r = api.client.post("/api/documents", json={"title": "t", "raw_text": "secret\x00text"})
    assert r.status_code == 422
    assert "secret" not in r.text
    assert r.json()["detail"][0]["msg"] == "raw_text must not contain the NUL character (\\u0000)"
    assert api.db.added == []


@pytest.mark.parametrize("data", [{"title": "t\x00"}, {"title": "t", "case_id": "c\x00"}])
def test_upload_form_fields_with_nul_are_422(api, data):
    r = api.client.post("/api/documents/upload", data=data,
                        files={"file": ("a.pdf", _pdf_bytes(), "application/pdf")})
    assert r.status_code == 422, r.text
    assert api.db.added == []


def test_engine_hides_bind_parameters_from_errors():
    assert engine.hide_parameters is True


# --- T-A3-4: quota lock -----------------------------------------------------------

def test_quota_check_locks_the_user_row_first(api):
    api.mp.setattr(settings, "max_documents_per_user", 5)
    assert api.client.post("/api/documents", json={"title": "t", "raw_text": "x"}).status_code == 201
    first = str(api.db.statements[0])
    assert "FROM users" in first and "FOR UPDATE" in first
    # the lock, the count, then the documents-version bump in the same transaction (T-B1-2)
    assert len(api.db.statements) == 3
    assert "UPDATE users SET docs_version" in str(api.db.statements[2])


# --- T-A3-5: email normalisation --------------------------------------------------

def test_normalise_email_matches_what_register_stores():
    nfd = "Cafe\u0301@Example.com "
    stored = UserCreate(email=nfd, password="supersecret").email
    assert normalise_email(nfd) == stored == unicodedata.normalize("NFC", "cafe\u0301@example.com")
    assert normalise_email("not an email\x00") == "not an email\x00"


# --- T-A3-6: messages --------------------------------------------------------------

@pytest.mark.parametrize("meta", [
    {"a": float("nan")}, {"a": {"b": {"c": {"d": {"e": {"f": {"g": 1}}}}}}},
    {"k": "v" * 20000}, {"k": "\x00"},
])
def test_no_value_error_prefix_on_any_limit_message(meta):
    with pytest.raises(ValueError) as exc:
        DocumentCreate(title="t", raw_text="x", metadata=meta)
    for err in exc.value.errors():
        assert not err["msg"].startswith("Value error"), err["msg"]
