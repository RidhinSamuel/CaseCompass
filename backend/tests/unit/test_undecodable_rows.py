"""Unit tests (no database) for the RecursionError / undecodable-row fallbacks
(T-A1b-07, T-A1b-08). The real-Postgres versions are in tests/functional/test_a1b_retest_db.py.
"""
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.api.routes import documents as docs
from app.db.session import get_db
from app.schemas.document import DocumentRead

pytestmark = pytest.mark.unit


def _row(status="pending"):
    return DocumentRead(
        id=uuid.uuid4(), user_id=uuid.uuid4(), case_id=None, title="t", source_filename=None,
        status=status, chunk_count=0, created_at=datetime.now(UTC),
        extraction=None, failure_reason=None,
    )


class FakeDb:
    def __init__(self, status="failed", rowcount=1):
        self.status, self.rowcount, self.executed, self.commits = status, rowcount, [], 0

    def rollback(self):
        pass

    def commit(self):
        self.commits += 1

    def execute(self, stmt):
        self.executed.append(stmt)
        return SimpleNamespace(
            scalar_one_or_none=lambda: self.status, rowcount=self.rowcount
        )


@pytest.fixture()
def api(app, client, monkeypatch):
    holder = SimpleNamespace(db=FakeDb(), queued=[])
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())
    app.dependency_overrides[get_db] = lambda: holder.db

    def boom(*_a, **_k):
        raise RecursionError

    async def fake_queue(doc_id):
        holder.queued.append(doc_id)

    monkeypatch.setattr(docs, "_get_owned", boom)
    monkeypatch.setattr(docs, "_queue", fake_queue)
    monkeypatch.setattr(
        docs, "_safe_read_rows",
        lambda *_a: [] if holder.db.status is None else [_row(holder.db.status)],
    )
    holder.client = client
    yield holder
    app.dependency_overrides.clear()


def test_retry_repairs_an_undecodable_failed_row(api):
    doc = uuid.uuid4()
    resp = api.client.post(f"/api/documents/{doc}/retry")
    assert resp.status_code == 200
    assert api.queued == [doc]
    assert api.db.commits == 1


def test_retry_of_an_undecodable_row_that_is_not_failed_is_409(api):
    api.db.status = "ready"
    assert api.client.post(f"/api/documents/{uuid.uuid4()}/retry").status_code == 409
    assert api.queued == []


def test_retry_of_an_undecodable_row_of_another_user_is_404(api):
    api.db.status = None
    assert api.client.post(f"/api/documents/{uuid.uuid4()}/retry").status_code == 404
    assert api.queued == []


def test_get_falls_back_on_recursion_error(api, monkeypatch):
    assert api.client.get(f"/api/documents/{uuid.uuid4()}").status_code == 200
    monkeypatch.setattr(docs, "_safe_read_rows", lambda *_a: [])
    assert api.client.get(f"/api/documents/{uuid.uuid4()}").status_code == 404


def test_delete_falls_back_on_recursion_error(api):
    assert api.client.delete(f"/api/documents/{uuid.uuid4()}").status_code == 204
    api.db.rowcount = 0
    assert api.client.delete(f"/api/documents/{uuid.uuid4()}").status_code == 404


def test_list_falls_back_on_recursion_error(api):
    class Boom(FakeDb):
        def execute(self, stmt):
            raise RecursionError

    api.db = Boom()
    assert api.client.get("/api/documents").status_code == 200
