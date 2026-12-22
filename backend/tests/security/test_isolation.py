"""CC-120: route-level authorization isolation through the real HTTP API on real Postgres.

User A owns a case with a document; user B (same case id, near-identical text) must never see,
change or delete anything of A's, on any route that takes an id.
"""
import uuid

import pytest
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.chunk import DocumentChunk
from app.models.document import Document
from tests.security.conftest import db_security

pytestmark = db_security

TEXT = ("The builder shall pay compensation at nine percent per annum for delay in handing "
        "possession of the flat to the buyer.")
QUESTION = "what compensation does the builder pay for delay in possession"
NOT_FOUND = "I could not find that in your documents."


@pytest.fixture()
def duo(world):
    a, ah, a_id, _ = world.new_user("isoa")
    b, bh, b_id, _ = world.new_user("isob")
    doc_id = world.add_document(a, ah, TEXT, case_id="CASE-1", title="A doc")
    return world, (a, ah, a_id), (b, bh, b_id), doc_id


def test_search_same_case_id_returns_nothing_from_other_user(duo):
    world, (a, ah, _), (b, bh, b_id), _ = duo
    world.add_document(b, bh, "Unrelated tenancy text about rent and deposits.", case_id="CASE-1")
    mine = world.search(a, ah, QUESTION, case_id="CASE-1").json()
    assert mine["hits"], "sanity: the owner finds their own document"
    # B has a different document in the same case id; B's search must never return A's text.
    theirs = world.search(b, bh, QUESTION, case_id="CASE-1")
    assert theirs.status_code == 200
    assert all("compensation" not in h["content"] for h in theirs.json()["hits"])
    assert all(h["document_title"] != "A doc" for h in theirs.json()["hits"])


def test_search_with_no_documents_gives_zero_hits_and_fixed_answer(duo):
    world, _a, (b, bh, _), _ = duo
    for extra in ({}, {"case_id": "CASE-1"}):
        r = world.search(b, bh, QUESTION, **extra)
        assert r.status_code == 200
        assert r.json()["hits"] == [] and r.json()["answer"] == NOT_FOUND
    assert world.llm.calls == []  # nothing retrieved: the model is never called


def test_search_near_identical_text_returns_only_own_chunks(duo):
    world, (a, ah, a_id), (b, bh, b_id), doc_a = duo
    doc_b = world.add_document(b, bh, TEXT + " B variant.", case_id="CASE-1", title="B doc")
    for client, headers, mine, theirs in ((a, ah, doc_a, doc_b), (b, bh, doc_b, doc_a)):
        hits = world.search(client, headers, QUESTION, case_id="CASE-1").json()["hits"]
        assert hits
        assert {h["document_id"] for h in hits} == {mine}
        assert theirs not in {h["document_id"] for h in hits}


@pytest.mark.parametrize("method,path_tpl", [
    ("get", "/api/documents/{id}"),
    ("delete", "/api/documents/{id}"),
    ("post", "/api/documents/{id}/retry"),
])
def test_other_users_document_id_is_404_not_403(duo, method, path_tpl):
    """IDOR sweep over every document route that takes an id."""
    world, (a, ah, a_id), (b, bh, _), doc_id = duo
    r = getattr(b, method)(path_tpl.format(id=doc_id), headers=bh)
    assert r.status_code == 404, (method, path_tpl, r.status_code, r.text)
    assert r.json()["detail"] == "Document not found"
    # A's document is unchanged and still owned by A.
    with SessionLocal() as db:
        doc = db.get(Document, uuid.UUID(doc_id))
        assert doc is not None and doc.user_id == a_id and doc.status == "ready"
        assert doc.chunk_count >= 1
    assert a.get(f"/api/documents/{doc_id}", headers=ah).status_code == 200


def test_unknown_document_id_looks_identical_to_other_users_id(duo):
    """No oracle: a foreign id and an id that does not exist give the same response."""
    world, _a, (b, bh, _), doc_id = duo
    foreign = b.get(f"/api/documents/{doc_id}", headers=bh)
    missing = b.get(f"/api/documents/{uuid.uuid4()}", headers=bh)
    assert (foreign.status_code, foreign.json()) == (missing.status_code, missing.json())


def test_retry_of_failed_foreign_document_is_404_and_leaves_it_failed(duo):
    world, (a, ah, a_id), (b, bh, _), doc_id = duo
    with SessionLocal() as db:
        db.get(Document, uuid.UUID(doc_id)).status = "failed"
        db.commit()
    assert b.post(f"/api/documents/{doc_id}/retry", headers=bh).status_code == 404
    with SessionLocal() as db:
        assert db.get(Document, uuid.UUID(doc_id)).status == "failed"


def test_list_never_contains_other_users_documents(duo):
    world, (a, ah, _), (b, bh, _), doc_id = duo
    assert [d["id"] for d in b.get("/api/documents", headers=bh).json()] == []
    assert [d["id"] for d in a.get("/api/documents", headers=ah).json()] == [doc_id]


def test_case_routes_isolated_even_when_case_id_equals_other_users(duo):
    world, _a, (b, bh, _), _ = duo
    assert b.get("/api/cases", headers=bh).json() == []
    assert b.get("/api/cases/CASE-1", headers=bh).status_code == 404


def test_every_id_route_rejects_anonymous_and_cross_user(duo):
    """Sweep: each (method, path) takes A's ids; anonymous gets 401, B gets 404 or an empty
    result, never A's data."""
    world, (a, ah, _), (b, bh, _), doc_id = duo
    anon = world.new_client()
    id_routes = [("get", f"/api/documents/{doc_id}"), ("delete", f"/api/documents/{doc_id}"),
                 ("post", f"/api/documents/{doc_id}/retry"), ("get", "/api/cases/CASE-1")]
    for method, path in id_routes:
        assert getattr(anon, method)(path).status_code == 401, path
        assert getattr(b, method)(path, headers=bh).status_code == 404, path
    assert anon.get("/api/documents").status_code == 401
    assert anon.get("/api/cases").status_code == 401
    assert anon.post("/api/search", json={"query": "x"}).status_code == 401
    assert anon.post("/api/documents", json={"title": "t", "raw_text": "x"}).status_code == 401


def test_cache_entries_are_per_user(duo, monkeypatch):
    """Cache (CC-061): B asking the very same question as A never gets A's cached answer."""
    from app.core.config import settings
    from app.core.redis_client import redis_gate

    if not settings.redis_url:
        pytest.skip("needs Redis (REDIS_URL) for the query cache")
    redis_gate.reset()
    world, (a, ah, _), (b, bh, _), _ = duo
    first = world.search(a, ah, QUESTION, case_id="CASE-1")
    again = world.search(a, ah, QUESTION, case_id="CASE-1")
    assert again.headers.get("X-Cache") == "hit"
    theirs = world.search(b, bh, QUESTION, case_id="CASE-1")
    assert theirs.headers.get("X-Cache") != "hit"
    assert theirs.json()["hits"] == [] and theirs.json()["answer"] == NOT_FOUND
    assert first.json()["hits"]


def test_system_cache_stats_do_not_expose_other_users_data(duo):
    world, _a, (b, bh, _), _ = duo
    r = b.get("/api/system/cache", headers=bh)
    assert r.status_code == 200, r.text  # T-A5-5: strict, the route exists
    assert "CASE-1" not in r.text and "compensation" not in r.text


def test_delete_removes_chunks_from_search_immediately(duo):
    world, (a, ah, a_id), _b, doc_id = duo
    assert world.search(a, ah, QUESTION, case_id="CASE-1").json()["hits"]
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(DocumentChunk)
                         .where(DocumentChunk.document_id == uuid.UUID(doc_id))) >= 1
    assert a.delete(f"/api/documents/{doc_id}", headers=ah).status_code == 204
    after = world.search(a, ah, QUESTION, case_id="CASE-1").json()
    assert after["hits"] == [] and after["answer"] == NOT_FOUND
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(DocumentChunk)
                         .where(DocumentChunk.document_id == uuid.UUID(doc_id))) == 0


def test_user_id_in_body_or_query_cannot_widen_scope(duo):
    """Extra fields naming another user are ignored: results stay scoped to the token's user."""
    world, (a, ah, a_id), (b, bh, _), _ = duo
    r = b.post("/api/search", headers=bh,
               json={"query": QUESTION, "user_id": str(a_id), "case_id": "CASE-1"})
    assert r.status_code in (200, 422)
    if r.status_code == 200:
        assert r.json()["hits"] == []
    r = b.get(f"/api/documents?user_id={a_id}", headers=bh)
    assert r.status_code == 200 and r.json() == []
    create = b.post("/api/documents", headers=bh, json={
        "title": "t", "raw_text": "hello", "user_id": str(a_id)})
    if create.status_code == 201:
        assert create.json()["user_id"] != str(a_id)
