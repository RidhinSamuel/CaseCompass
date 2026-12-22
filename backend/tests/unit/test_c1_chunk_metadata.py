"""CC-034 (ticket C1): chunk `permissions`, `tags` and `source`, unit level.

Owner decisions (docs/REQUIREMENTS.md, "Owner answers and decisions", Q5): `permissions` is
private-only for now (the only allowed value, stored and validated so a later multi-user model
can extend it), `tags` are free labels, `source` is `upload` or `paste`. Real-Postgres checks
(migration, SQL scoping, tag filter) are in tests/functional/test_c1_chunk_metadata_db.py.
"""
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.api.routes import documents as documents_route
from app.core import text_safety
from app.core.text_safety import MAX_TAG_LENGTH, MAX_TAGS, clean_tags
from app.db.session import get_db
from app.schemas.document import DocumentCreate, SearchHit, SearchRequest
from app.services.cache import QueryCache
from app.workers import ingest_worker as w
from tests.redis_support import fake_client, gate_with
from tests.unit.test_ingest_worker import FakeSession, Store

pytestmark = pytest.mark.unit


# --- clean_tags (core/text_safety.py) ----------------------------------------------------


def test_clean_tags_trims_casefolds_collapses_spaces_and_dedupes_in_order():
    raw = ["  Lease ", "LEASE", "Force  Majeure", "force majeure", "Roof"]
    assert clean_tags(raw, "tags") == ["lease", "force majeure", "roof"]


def test_clean_tags_casefold_handles_non_ascii():
    assert clean_tags(["STRASSE", "Straße"], "tags") == ["strasse"]  # casefold ss == ß


def test_clean_tags_drops_blank_items_and_none_means_empty():
    assert clean_tags(["", "   ", "a"], "tags") == ["a"]
    assert clean_tags(None, "tags") == []
    assert clean_tags([], "tags") == []


def test_clean_tags_limits():
    assert len(clean_tags([f"t{i}" for i in range(MAX_TAGS)], "tags")) == MAX_TAGS
    with pytest.raises(Exception, match="at most"):
        clean_tags([f"t{i}" for i in range(MAX_TAGS + 1)], "tags")
    # duplicates do not count against the limit (they are removed first)
    assert clean_tags(["a"] * 50, "tags") == ["a"]
    assert clean_tags(["x" * MAX_TAG_LENGTH], "tags")
    with pytest.raises(Exception, match="characters"):
        clean_tags(["x" * (MAX_TAG_LENGTH + 1)], "tags")


@pytest.mark.parametrize("bad", ["a\x00b", "a\x07b", "a\u202eb", "\x00"])
def test_clean_tags_rejects_nul_and_control_characters(bad):
    with pytest.raises(Exception, match=r"control|NUL"):
        clean_tags([bad], "tags")


def test_clean_tags_rejects_non_strings():
    with pytest.raises(Exception, match="text"):
        clean_tags([1], "tags")  # type: ignore[list-item]


def test_clean_tags_is_the_text_safety_module_function():
    assert text_safety.clean_tags is clean_tags


# --- schemas -----------------------------------------------------------------------------


def test_document_create_tags_default_empty_and_normalised():
    assert DocumentCreate(title="t", raw_text="x").tags == []
    assert DocumentCreate(title="t", raw_text="x", tags=[" A ", "a", "B"]).tags == ["a", "b"]


@pytest.mark.parametrize(
    "tags", [["a\x00"], [f"t{i}" for i in range(MAX_TAGS + 1)], ["x" * (MAX_TAG_LENGTH + 1)], "lease"]
)
def test_document_create_rejects_bad_tags(tags):
    with pytest.raises(ValidationError):
        DocumentCreate(title="t", raw_text="x", tags=tags)


def test_search_request_filters_are_validated():
    r = SearchRequest(query="q", tags=["Lease", "lease"], source="upload")
    assert r.tags == ["lease"] and r.source == "upload"
    assert SearchRequest(query="q").tags is None and SearchRequest(query="q").source is None
    assert SearchRequest(query="q", tags=[]).tags is None  # an empty filter is no filter
    with pytest.raises(ValidationError):
        SearchRequest(query="q", source="email")
    with pytest.raises(ValidationError):
        SearchRequest(query="q", tags=["a\x00"])


def test_search_hit_exposes_source_and_tags_with_safe_defaults():
    base = {
        "chunk_id": uuid.uuid4(), "document_id": uuid.uuid4(), "document_title": "t",
        "content": "c", "score": 0.5, "case_id": None, "chunk_index": 0,
    }
    assert SearchHit(**base).tags == [] and SearchHit(**base).source is None  # old cache entries
    hit = SearchHit(**base, source="paste", tags=["a"])
    assert hit.model_dump(mode="json")["source"] == "paste"
    assert hit.model_dump(mode="json")["tags"] == ["a"]


# --- documents API: create / upload ------------------------------------------------------


class FakeDb:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    def rollback(self):
        pass

    def commit(self):
        pass

    def execute(self, *_a, **_k):
        return SimpleNamespace(one=lambda: (0, 0))

    def refresh(self, obj):
        obj.id = uuid.uuid4()
        obj.chunk_count = 0
        obj.created_at = datetime.now(UTC)


@pytest.fixture()
def api(app, client, monkeypatch):
    db = FakeDb()

    async def fake_publish(_msg):
        return None

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())
    yield SimpleNamespace(client=client, db=db)
    app.dependency_overrides.clear()


def _pdf(text: str = "legal text") -> bytes:
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_create_stores_normalised_tags_source_paste_and_private_permissions(api):
    r = api.client.post(
        "/api/documents",
        json={"title": "T", "raw_text": "hello", "tags": [" Lease ", "LEASE", "Roof"]},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["tags"] == ["lease", "roof"] and body["source"] == "paste"
    row = api.db.added[0]
    assert row.tags == ["lease", "roof"]
    assert row.source == "paste"
    assert row.permissions == "private"


def test_create_without_tags_gives_empty_list(api):
    r = api.client.post("/api/documents", json={"title": "T", "raw_text": "hello"})
    assert r.status_code == 201
    assert r.json()["tags"] == [] and api.db.added[0].tags == []


def test_client_cannot_set_source_or_permissions_on_create(api):
    r = api.client.post(
        "/api/documents",
        json={"title": "T", "raw_text": "x", "source": "upload", "permissions": "public"},
    )
    assert r.status_code == 201
    row = api.db.added[0]
    assert row.source == "paste" and row.permissions == "private"


@pytest.mark.parametrize(
    "tags", [["a\x00b"], [f"t{i}" for i in range(MAX_TAGS + 1)], ["x" * (MAX_TAG_LENGTH + 1)]]
)
def test_create_bad_tags_is_422_and_nothing_stored(api, tags):
    r = api.client.post("/api/documents", json={"title": "T", "raw_text": "x", "tags": tags})
    assert r.status_code == 422
    assert api.db.added == []


def _upload(api, tags=None, **extra):
    data = {"title": "My case", **extra}
    if tags is not None:
        data["tags"] = tags  # a list becomes repeated form fields
    return api.client.post(
        "/api/documents/upload", data=data, files={"file": ("case.pdf", _pdf(), "application/pdf")}
    )


def test_upload_stores_repeated_tag_fields_source_upload(api):
    r = _upload(api, tags=["Lease", " roof ", "LEASE"])
    assert r.status_code == 201, r.text
    assert r.json()["tags"] == ["lease", "roof"] and r.json()["source"] == "upload"
    row = api.db.added[0]
    assert row.tags == ["lease", "roof"] and row.source == "upload" and row.permissions == "private"


def test_upload_without_tags_gives_empty_list(api):
    r = _upload(api)
    assert r.status_code == 201 and r.json()["tags"] == []


@pytest.mark.parametrize(
    "tags", [["a\x00b"], [f"t{i}" for i in range(MAX_TAGS + 1)], ["x" * (MAX_TAG_LENGTH + 1)]]
)
def test_upload_bad_tags_is_422_and_nothing_stored(api, tags):
    r = _upload(api, tags=tags)
    assert r.status_code == 422, r.text
    assert api.db.added == []


# --- worker -------------------------------------------------------------------------------


def _doc(text, tags=("lease", "roof"), source="upload"):
    return SimpleNamespace(
        id=uuid.uuid4(), user_id=uuid.uuid4(), case_id="C-1", source_filename="a.pdf",
        raw_text=text, status="pending", chunk_count=0, doc_metadata={},
        tags=list(tags), source=source, permissions="private",
    )


@pytest.fixture()
def run(monkeypatch):
    monkeypatch.setattr(w, "chunk_text", lambda t: [p for p in t.split("|") if p.strip()])
    monkeypatch.setattr(w, "embed_texts", lambda ts: [[0.1] * 384 for _ in ts])
    monkeypatch.setattr(w.settings, "max_ingest_attempts", 3)
    return lambda store, doc: w.process_document(doc.id, session_factory=lambda: FakeSession(store))


def test_worker_writes_permissions_tags_source_on_every_chunk(run):
    doc = _doc("one|two|three")
    store = Store(doc)
    assert run(store, doc) == "ingested"
    assert len(store.chunks) == 3
    assert all(c.permissions == "private" for c in store.chunks)
    assert all(c.tags == ["lease", "roof"] for c in store.chunks)
    assert all(c.source == "upload" for c in store.chunks)


def test_worker_chunk_tags_are_a_copy_not_the_documents_list(run):
    doc = _doc("one|two")
    store = Store(doc)
    run(store, doc)
    store.chunks[0].tags.append("x")
    assert doc.tags == ["lease", "roof"] and store.chunks[1].tags == ["lease", "roof"]


def test_worker_reprocessing_keeps_the_fields_and_does_not_double_chunks(run):
    doc = _doc("one|two")
    store = Store(doc)
    assert run(store, doc) == "ingested"
    doc.status = "pending"  # the user's retry / the sweeper
    assert run(store, doc) == "ingested"
    assert len(store.chunks) == 2
    assert all(c.permissions == "private" and c.source == "upload" for c in store.chunks)


def test_worker_pasted_document_gets_source_paste(run):
    doc = _doc("one", source="paste", tags=())
    store = Store(doc)
    run(store, doc)
    assert store.chunks[0].source == "paste" and store.chunks[0].tags == []


# --- query cache: tag / source filters are part of the key -------------------------------


def test_cache_key_differs_per_tag_and_source_filter_and_ignores_tag_order_and_case():
    cache = QueryCache(gate_with(fake_client()))
    u = str(uuid.uuid4())

    def key(**kw):
        ctx = cache.begin(u, "C", "question text", 5, 1, **kw)
        assert ctx is not None
        return ctx.exact_key

    plain = key()
    assert key(tags=None) == plain and key(tags=[]) == plain
    assert key(tags=["lease"]) != plain
    assert key(tags=["lease"]) != key(tags=["roof"])
    assert key(tags=["lease", "roof"]) == key(tags=["roof", "lease"])
    assert key(source="upload") != plain and key(source="upload") != key(source="paste")
    assert "lease" not in key(tags=["lease"])  # no raw filter text in Redis keys


# --- migration chain ---------------------------------------------------------------------


def test_alembic_has_a_single_head_after_the_current_one():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[2]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["0007_chunk_metadata"]
    assert script.get_revision("0007_chunk_metadata").down_revision == (
        "0006_users_docs_version"
    )


# --- search: filters reach retrieval, hits expose source and tags ------------------------


def test_search_route_passes_filters_only_when_given(app, client, monkeypatch):
    from app.api.routes import search as search_route
    from app.schemas.document import SearchResponse

    seen: list[dict] = []

    def fake_answer(_db, **kw):
        seen.append(kw)
        return SearchResponse(query=kw["query"], answer="ok", hits=[])

    monkeypatch.setattr(search_route, "answer_question", fake_answer)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="u1", docs_version=0)
    app.dependency_overrides[get_db] = lambda: None
    search_route.per_minute_limiter.reset()
    search_route.per_day_limiter.reset()
    try:
        assert client.post("/api/search", json={"query": "q"}).status_code == 200
        assert "tags" not in seen[0] and "source" not in seen[0]
        r = client.post("/api/search", json={"query": "q", "tags": ["Lease"], "source": "paste"})
        assert r.status_code == 200
        assert seen[1]["tags"] == ["lease"] and seen[1]["source"] == "paste"
        assert client.post("/api/search", json={"query": "q", "source": "x"}).status_code == 422
    finally:
        app.dependency_overrides.clear()
        search_route.per_minute_limiter.reset()
        search_route.per_day_limiter.reset()


def test_answer_question_returns_source_and_tags_on_each_hit(monkeypatch):
    from app.services import rag
    from app.services.hybrid_search import RetrievedChunk

    chunk = RetrievedChunk(
        chunk_id=uuid.uuid4(), document_id=uuid.uuid4(), document_title="t", content="c",
        score=0.9, case_id="C", chunk_index=0, source="upload", tags=["lease"],
    )
    got: dict = {}

    def fake_search(_db, **kw):
        got.update(kw)
        return [chunk]

    monkeypatch.setattr(rag, "hybrid_search", fake_search)
    monkeypatch.setattr(rag, "embed_query", lambda _q: [0.0] * 384)
    monkeypatch.setattr(rag, "_generate", lambda _m: "answer [1]")
    out = rag.answer_question(
        None, user_id=uuid.uuid4(), query="q", tags=["lease"], source="upload"
    )
    assert got["tags"] == ["lease"] and got["source"] == "upload"
    assert out.hits[0].source == "upload" and out.hits[0].tags == ["lease"]
