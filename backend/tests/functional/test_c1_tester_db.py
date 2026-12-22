"""Independent tester probes for CC-034 (ticket C1): break attempts on tags/source/permissions.

Real Postgres + pgvector, real fastembed embedder, ingest worker called directly.
"""
import contextlib
import os
import uuid

import pytest
from sqlalchemy import delete, text

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1", reason="Set RUN_FUNCTIONAL_TESTS=1 with Postgres."
)
pytestmark = [pytest.mark.functional, needs_db]


def _register(client, monkeypatch_done=True):
    from app.api.routes import auth as auth_route

    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()
    email = f"t1-{uuid.uuid4().hex}@example.com"
    assert client.post("/api/auth/register",
                       json={"email": email, "password": "supersecret"}).status_code == 201
    tok = client.post("/api/auth/login",
                      data={"username": email, "password": "supersecret"}).json()["access_token"]
    return email, {"Authorization": f"Bearer {tok}"}


@pytest.fixture()
def world(client, monkeypatch):
    from app.api.routes import documents as documents_route
    from app.db.session import SessionLocal
    from app.models.user import User

    async def fake_publish(_m):
        return None

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    a = _register(client)
    b = _register(client)
    yield client, a, b
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email.in_([a[0], b[0]])))
        db.commit()


def _ingest(doc_id):
    from app.workers import ingest_worker as w

    assert w.process_document(uuid.UUID(doc_id)) == "ingested"


def _make(client, h, title, text_, tags=None, case=None):
    body = {"title": title, "raw_text": text_, "tags": tags or []}
    if case:
        body["case_id"] = case
    r = client.post("/api/documents", headers=h, json=body)
    assert r.status_code == 201, r.text
    _ingest(r.json()["id"])
    return r.json()["id"]


def _search(client, h, **kw):
    body = {"query": "roof lease repair", **kw}
    return client.post("/api/search", headers=h, json=body)


@pytest.fixture(autouse=True)
def _fake_llm(monkeypatch):
    from app.services import rag

    class _Msg:
        content = "ok"

    class _Choice:
        message = _Msg()

    class _Resp:
        choices = [_Choice()]

    class _C:
        class chat:  # noqa: N801  (mimics the OpenAI client attribute path)
            class completions:  # noqa: N801
                @staticmethod
                def create(**_k):
                    return _Resp()

    monkeypatch.setattr(rag, "_client", lambda *a, **k: _C(), raising=False)


def test_tag_filter_no_cross_user_leak_and_source_filter(world):
    client, a, b = world
    _make(client, a[1], "A doc", "The roof lease repair clause binds the tenant.", ["Lease"])
    _make(client, b[1], "B doc", "roof lease repair roof lease repair for B only", ["lease"])
    ra = _search(client, a[1], tags=["lease"])
    if ra.status_code != 200:
        pytest.skip(f"search not runnable offline: {ra.status_code} {ra.text[:200]}")
    titles = {h["document_title"] for h in ra.json()["hits"]}
    assert titles == {"A doc"}
    assert _search(client, a[1], tags=["nomatch"]).json()["hits"] == []
    assert {h["document_title"] for h in _search(client, a[1], source="paste").json()["hits"]} == {"A doc"}
    assert _search(client, a[1], source="upload").json()["hits"] == []
    for h in ra.json()["hits"]:
        assert h["tags"] == ["lease"] and h["source"] == "paste"


@pytest.mark.parametrize("tag", [
    "'; DROP TABLE document_chunks; --", "\" OR 1=1 --", "a}', '{b", "{a,b}", "a,b", "%", "\\",
    "\u202eevil", "\ufeffzero", "caf\u00e9", "\U0001f600", "x" * 40,
])
def test_hostile_tags_are_stored_literally_or_rejected_never_break(world, tag):
    client, a, b = world
    r = client.post("/api/documents", headers=a[1],
                    json={"title": "H", "raw_text": "roof lease repair text", "tags": [tag]})
    assert r.status_code in (201, 422), r.text
    s = client.post("/api/search", headers=a[1], json={"query": "roof lease", "tags": [tag]})
    assert s.status_code in (200, 422, 503), s.text
    from app.db.session import SessionLocal
    with SessionLocal() as db:
        assert db.execute(text("SELECT to_regclass('document_chunks')")).scalar() is not None
    if r.status_code == 201:
        stored = r.json()["tags"]
        assert len(stored) == 1 and len(stored[0]) <= 40


@pytest.mark.parametrize("tags", [
    ["x" * 41], [f"t{i}" for i in range(11)], ["a\x00b"], [1], [None], [["a"]], "lease",
    ["\u200bhidden"], [f"t{i}" for i in range(101)],
])
def test_invalid_tags_are_422_on_create_and_search(world, tags):
    client, a, _ = world
    r = client.post("/api/documents", headers=a[1],
                    json={"title": "H", "raw_text": "x", "tags": tags})
    assert r.status_code == 422, (tags, r.status_code, r.text[:200])
    s = client.post("/api/search", headers=a[1], json={"query": "q", "tags": tags})
    assert s.status_code == 422, (tags, s.status_code, s.text[:200])


def test_client_cannot_choose_source_or_permissions(world):
    client, a, _ = world
    r = client.post("/api/documents", headers=a[1],
                    json={"title": "H", "raw_text": "x", "source": "upload", "permissions": "public"})
    assert r.status_code == 201
    assert r.json()["source"] == "paste"
    up = client.post("/api/documents/upload", headers=a[1],
                     data={"title": "P", "source": "paste", "permissions": "public"},
                     files={"file": ("a.pdf", __import__("tests.functional.test_c1_chunk_metadata_db",
                            fromlist=["x"])._pdf_bytes(), "application/pdf")})
    assert up.status_code == 201, up.text
    assert up.json()["source"] == "upload"


def test_bad_source_filter_is_422(world):
    client, a, _ = world
    for bad in ("email", "UPLOAD", "", "paste' OR '1'='1"):
        assert client.post("/api/search", headers=a[1],
                           json={"query": "q", "source": bad}).status_code == 422, bad


def test_upload_tags_repeated_form_field_and_limits(world):
    client, a, _ = world
    from tests.functional.test_c1_chunk_metadata_db import _pdf_bytes
    f = {"file": ("a.pdf", _pdf_bytes(), "application/pdf")}
    r = client.post("/api/documents/upload", headers=a[1],
                    data={"title": "P", "tags": ["A", "a", " b "]}, files=f)
    assert r.status_code == 201 and r.json()["tags"] == ["a", "b"]
    r = client.post("/api/documents/upload", headers=a[1],
                    data={"title": "P", "tags": [f"t{i}" for i in range(11)]}, files=f)
    assert r.status_code == 422
    r = client.post("/api/documents/upload", headers=a[1],
                    data={"title": "P", "tags": ["a\x00"]}, files=f)
    assert r.status_code == 422
    r = client.post("/api/documents/upload", headers=a[1],
                    data={"title": "P", "tags": "x" * 41}, files=f)
    assert r.status_code == 422


def test_cache_key_differs_per_filter_and_is_order_insensitive():
    from app.services.cache import QueryCache

    c = QueryCache.__new__(QueryCache)
    with contextlib.suppress(Exception):
        c.__init__()
    u = uuid.uuid4()

    def key(**kw):
        ctx = c.begin(u, None, "q", 5, 1, **kw)
        return ctx and ctx.exact_key

    base = key()
    if base is None:
        pytest.skip("cache disabled in this environment")
    ks = {base, key(tags=["a"]), key(tags=["b"]), key(source="upload"), key(source="paste"),
          key(tags=["a"], source="paste"), key(tags=["a", "b"])}
    assert len(ks) == 7
    assert key(tags=["b", "a"]) == key(tags=["a", "b"])
    assert key(tags=[]) == base and key(tags=None, source=None) == base
