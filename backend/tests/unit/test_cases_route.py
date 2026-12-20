"""Cases and system-info routes (database mocked; the real queries run in the functional test)."""
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes.cases import summarize
from app.db.session import get_db

pytestmark = pytest.mark.unit

T0 = datetime(2026, 1, 1, tzinfo=UTC)


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows

    def scalars(self):
        return self

    def __iter__(self):
        return iter(self.rows)


class FakeDb:
    """First execute() is the group query; a second one (if any) returns documents."""

    def __init__(self, group_rows, docs=()):
        self.results = [FakeResult(group_rows), FakeResult(list(docs))]

    def execute(self, _stmt):
        return self.results.pop(0)


def test_summarize_merges_statuses_and_orders_newest_first():
    rows = [
        ("A", "ready", 2, 10, T0),
        ("A", "failed", 1, 0, T0 + timedelta(days=2)),
        ("B", "pending", 1, 0, T0 + timedelta(days=1)),
    ]
    out = summarize(rows)
    assert [c.case_id for c in out] == ["A", "B"]
    a = out[0]
    assert (a.document_count, a.chunk_count) == (3, 10)
    assert a.status_counts == {"ready": 2, "failed": 1}
    assert a.last_activity == T0 + timedelta(days=2)


def test_summarize_empty():
    assert summarize([]) == []


def test_summarize_null_chunk_sum_is_zero():
    assert summarize([("A", "pending", 1, None, T0)])[0].chunk_count == 0


@pytest.fixture()
def api(app, client):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())

    def _with(db):
        app.dependency_overrides[get_db] = lambda: db

    yield client, _with
    app.dependency_overrides.clear()


def test_list_cases(api):
    client, with_db = api
    with_db(FakeDb([("A", "ready", 2, 7, T0), ("A", "pending", 1, 0, T0)]))
    r = client.get("/api/cases")
    assert r.status_code == 200
    assert r.json() == [
        {
            "case_id": "A",
            "document_count": 3,
            "chunk_count": 7,
            "status_counts": {"ready": 2, "pending": 1},
            "last_activity": "2026-01-01T00:00:00Z",
        }
    ]


def test_list_cases_empty(api):
    client, with_db = api
    with_db(FakeDb([]))
    assert client.get("/api/cases").json() == []


def test_unknown_case_is_404(api):
    client, with_db = api
    with_db(FakeDb([]))
    r = client.get("/api/cases/nope")
    assert r.status_code == 404 and r.json()["detail"] == "Case not found"


def test_case_detail_returns_documents(api):
    client, with_db = api
    doc = SimpleNamespace(
        id=uuid.uuid4(), user_id=uuid.uuid4(), case_id="A", title="Doc", source_filename=None,
        status="ready", chunk_count=7, created_at=T0, extraction=None, failure_reason=None,
    )
    with_db(FakeDb([("A", "ready", 1, 7, T0)], [doc]))
    body = api[0].get("/api/cases/A").json()
    assert body["case_id"] == "A" and body["document_count"] == 1
    assert [d["title"] for d in body["documents"]] == ["Doc"]


def test_case_id_with_special_characters_reaches_the_handler(api):
    client, with_db = api
    seen = []

    class Db(FakeDb):
        def execute(self, stmt):
            seen.append(stmt.compile().params)
            return super().execute(stmt)

    with_db(Db([]))
    from urllib.parse import quote

    cid = "a/b?c%d e"
    assert client.get(f"/api/cases/{quote(cid, safe='')}").status_code == 404
    assert cid in seen[0].values()


def test_cases_require_login(client):
    assert client.get("/api/cases").status_code == 401
    assert client.get("/api/cases/x").status_code == 401
    assert client.get("/api/system/info").status_code == 401


def test_system_info(api):
    client, _ = api
    from app.core.config import settings

    body = client.get("/api/system/info").json()
    assert body == {
        "embedding_model": settings.hf_embedding_model,
        "embedding_dim": settings.embedding_dim,
        "llm_model": settings.gemini_model,
        "rerank_model": settings.rerank_model,
    }
