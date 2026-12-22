"""Functional (real Postgres + pgvector): CC-034 chunk `permissions`, `tags`, `source` (ticket C1).

* migration 0007 on a database that already holds users, documents and chunks (data kept,
  backfill, downgrade, upgrade again) - runs in its own throw-away database;
* retrieval scoping in SQL (a chunk whose `permissions` is not `private` is never returned or
  counted in the BM25 statistics), the optional tag / source filter, hits exposing both;
* the ingest worker writing the fields (idempotent) and the documents API round trip.

The retrieval tests run in one transaction that is rolled back, like test_hybrid_search.py.
"""
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.engine import make_url

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]

BACKEND = Path(__file__).resolve().parents[2]
Q = [1.0] + [0.0] * 383


def _vec(i: int) -> str:
    v = [0.0] * 384
    v[i % 384] = 1.0
    return "[" + ",".join(map(str, v)) + "]"


# --- migration 0007 ------------------------------------------------------------------------


def _alembic(url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}
    done = subprocess.run(
        [sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env,
        capture_output=True, text=True, timeout=300,
    )
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.fixture()
def scratch_db():
    """A new empty database on the same server; dropped afterwards."""
    base = make_url(os.environ["DATABASE_URL"])
    name = f"cc_c1_mig_{uuid.uuid4().hex[:10]}"
    admin = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    url = base.set(database=name).render_as_string(hide_password=False)
    try:
        yield url
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _columns(conn, table: str) -> set[str]:
    return {r[0] for r in conn.execute(text(
        "SELECT column_name FROM information_schema.columns WHERE table_name = :t"), {"t": table})}


def test_migration_0007_backfills_keeps_data_and_downgrades(scratch_db):
    _alembic(scratch_db, "upgrade", "0006_users_docs_version")
    engine = create_engine(scratch_db)
    user = uuid.uuid4()
    docs = {
        "pdf_mime": ("application/pdf", "a.pdf"),
        "pdf_name_only": (None, "Scan.PDF"),
        "pasted": (None, None),
        "txt_file": ("text/plain", "notes.txt"),
    }
    ids = {k: uuid.uuid4() for k in docs}
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email, hashed_password, is_active, docs_version)"
                       " VALUES (:i, 'm@t.local', 'x', true, 4)"), {"i": user})
        for key, (mime, fname) in docs.items():
            c.execute(text(
                "INSERT INTO documents (id, user_id, title, source_filename, mime_type, raw_text,"
                " status, chunk_count, doc_metadata, created_at, updated_at) VALUES"
                " (:i, :u, :k, :f, :m, 'raw', 'ready', 2, '{}', now(), now())"),
                {"i": ids[key], "u": user, "k": key, "f": fname, "m": mime})
            for n in range(2):
                c.execute(text(
                    "INSERT INTO document_chunks (id, document_id, user_id, chunk_index, content,"
                    " embedding, chunk_metadata, created_at, updated_at) VALUES (gen_random_uuid(),"
                    " :d, :u, :n, :t, CAST(:e AS vector), '{\"k\": 1}', now(), now())"),
                    {"d": ids[key], "u": user, "n": n, "t": f"{key} chunk {n} text", "e": _vec(n)})

    _alembic(scratch_db, "upgrade", "head")
    with engine.connect() as c:
        rows = c.execute(text(
            "SELECT d.title, c.source, c.permissions, c.tags, c.content, c.chunk_metadata->>'k',"
            " d.source, d.permissions, d.tags FROM document_chunks c JOIN documents d"
            " ON d.id = c.document_id ORDER BY d.title, c.chunk_index")).all()
        expected = {"pdf_mime": "upload", "pdf_name_only": "upload", "pasted": "paste",
                    "txt_file": "paste"}
        assert len(rows) == 8  # nothing lost
        for title, csrc, cperm, ctags, content, meta, dsrc, dperm, dtags in rows:
            assert csrc == dsrc == expected[title]
            assert cperm == dperm == "private"
            assert ctags == [] and dtags == []
            assert content.startswith(title) and meta == "1"
        assert c.execute(text("SELECT docs_version FROM users")).scalar() == 4  # not touched
        names = {r[0] for r in c.execute(text(
            "SELECT indexname FROM pg_indexes WHERE tablename = 'document_chunks'"))}
        assert "ix_chunks_tags" in names
        # the database rejects values the application does not know yet
        for sql in (
            "UPDATE document_chunks SET permissions = 'shared'",
            "UPDATE document_chunks SET source = 'email'",
            "UPDATE documents SET permissions = 'public'",
            "UPDATE documents SET source = 'email'",
            "UPDATE document_chunks SET tags = NULL",
        ):
            with pytest.raises(Exception, match=r"violat"), c.begin_nested():
                c.execute(text(sql))

    _alembic(scratch_db, "downgrade", "0006_users_docs_version")
    with engine.connect() as c:
        for table in ("document_chunks", "documents"):
            assert not ({"permissions", "tags", "source"} & _columns(c, table))
        assert c.execute(text("SELECT count(*) FROM document_chunks")).scalar() == 8
        assert c.execute(text("SELECT count(*) FROM documents")).scalar() == 4
        assert c.execute(text(
            "SELECT count(*) FROM document_chunks WHERE content LIKE '% chunk % text'"
        )).scalar() == 8
    _alembic(scratch_db, "upgrade", "head")  # up again after a downgrade
    with engine.connect() as c:
        assert c.execute(text(
            "SELECT count(*) FROM document_chunks WHERE permissions = 'private'")).scalar() == 8
    engine.dispose()


# --- retrieval scoping and filters (rolled-back transaction) --------------------------------


@pytest.fixture()
def db():
    from app.db.session import SessionLocal

    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _user(db, user_id):
    db.execute(text("INSERT INTO users (id, email, hashed_password, is_active, created_at,"
                    " updated_at) VALUES (:id, :e, 'x', true, now(), now())"),
               {"id": user_id, "e": f"{user_id}@t.local"})


def _doc(db, user_id, case_id=None, source="paste", tags=()):
    doc = uuid.uuid4()
    db.execute(text("INSERT INTO documents (id, user_id, case_id, title, raw_text, status,"
                    " chunk_count, doc_metadata, source, tags, created_at, updated_at) VALUES"
                    " (:id, :u, :c, 't', 'x', 'ready', 0, '{}', :s, :tags, now(), now())"),
               {"id": doc, "u": user_id, "c": case_id, "s": source, "tags": list(tags)})
    return doc


def _chunk(db, doc, user_id, i, content, *, permissions="private", tags=(), source="paste",
           vec=None):
    cid = uuid.uuid4()
    db.execute(text(
        "INSERT INTO document_chunks (id, document_id, user_id, chunk_index, content, embedding,"
        " chunk_metadata, permissions, tags, source, created_at, updated_at) VALUES (:id, :d, :u,"
        " :i, :t, CAST(:e AS vector), '{}', :p, :tags, :s, now(), now())"),
        {"id": cid, "d": doc, "u": user_id, "i": i, "t": content, "e": vec or _vec(i),
         "p": permissions, "tags": list(tags), "s": source})
    return cid


def _allow_other_permissions(db):
    """Crafted rows: the CHECK constraint is dropped inside this rolled-back transaction, so
    the SQL scope clause is tested on its own (a future permission value would pass it)."""
    db.execute(text("ALTER TABLE document_chunks DROP CONSTRAINT ck_chunks_permissions"))


def _search(db, user, query, **kw):
    from app.services.hybrid_search import retrieve_candidates

    return retrieve_candidates(db, user_id=user, query_text=query, query_embedding=Q, **kw)


def test_check_constraints_reject_unknown_permissions_and_source(db):
    user = uuid.uuid4()
    _user(db, user)
    doc = _doc(db, user)
    for kw in ({"permissions": "shared"}, {"source": "email"}):
        with pytest.raises(Exception, match="violat"), db.begin_nested():
            _chunk(db, doc, user, 0, "x", **kw)


def test_chunk_with_other_permissions_is_never_returned_by_either_branch(db):
    user = uuid.uuid4()
    _user(db, user)
    doc = _doc(db, user)
    mine = _chunk(db, doc, user, 1, "liquidated damages for delay in the contract")
    _allow_other_permissions(db)
    # the crafted chunk is the perfect match for the query text AND for the query vector
    crafted = _chunk(db, doc, user, 0, "liquidated damages liquidated damages delay",
                     permissions="shared", vec=_vec(0))
    got = _search(db, user, "liquidated damages delay")
    assert crafted not in {c.chunk_id for c in got}
    assert {c.chunk_id for c in got} == {mine}
    assert all(c.vector_rank is not None or c.bm25_rank is not None for c in got)


def test_chunk_with_other_permissions_is_not_counted_in_bm25_statistics(db):
    """A flood of non-private chunks would change N, df and the average length; the ranking of
    the private chunks must be exactly what it is without them."""
    from app.services.hybrid_search import retrieve_candidates  # noqa: F401

    user = uuid.uuid4()
    _user(db, user)
    doc = _doc(db, user)
    texts = ["alpha alpha beta filler words here", "beta gamma gamma", "alpha delta",
             "gamma delta beta beta"]
    for i, t in enumerate(texts):
        _chunk(db, doc, user, i, t)
    query = "alpha beta"
    before = {c.chunk_id: (c.bm25_rank, c.vector_rank) for c in _search(db, user, query)}

    _allow_other_permissions(db)
    for i in range(40):
        _chunk(db, doc, user, 100 + i, "alpha " * 5, permissions="shared")
    after = {c.chunk_id: (c.bm25_rank, c.vector_rank) for c in _search(db, user, query)}
    assert after == before

    # sanity: counting the flood WOULD change the order (idf of "alpha" collapses), so the
    # assertion above is sensitive to a statistics leak
    db.execute(text("UPDATE document_chunks SET permissions = 'private'"
                    " WHERE permissions = 'shared'"))
    leaked = {c.chunk_id: c.bm25_rank for c in _search(db, user, query)
              if c.chunk_id in before}
    assert leaked != {k: v[0] for k, v in before.items()}


def test_permissions_clause_is_in_every_branch_of_the_sql():
    from app.services.hybrid_search import _SCOPE

    assert "c.permissions = 'private'" in _SCOPE


def test_tag_filter_is_any_of_and_applies_inside_both_branches(db):
    user = uuid.uuid4()
    _user(db, user)
    doc = _doc(db, user)
    lease = _chunk(db, doc, user, 0, "the lease requires roof repair", tags=["lease"])
    both = _chunk(db, doc, user, 1, "the lease and the roof damages", tags=["lease", "roof"])
    roof = _chunk(db, doc, user, 2, "roof repair damages", tags=["roof"])
    plain = _chunk(db, doc, user, 3, "roof repair lease damages", tags=[])

    ids = lambda got: {c.chunk_id for c in got}  # noqa: E731
    assert ids(_search(db, user, "roof repair lease")) == {lease, both, roof, plain}
    assert ids(_search(db, user, "roof repair lease", tags=["lease"])) == {lease, both}
    assert ids(_search(db, user, "roof repair lease", tags=["roof", "nothing"])) == {both, roof}
    assert _search(db, user, "roof repair lease", tags=["nothing"]) == []
    # the dense branch is filtered too: with one candidate slot the nearest TAGGED chunk wins
    only = _search(db, user, "zzzz", tags=["roof"], candidates=1)
    assert len(only) == 1 and only[0].chunk_id in {both, roof}
    assert only[0].vector_rank == 1 and only[0].bm25_rank is None


def test_source_filter_and_tag_filter_combine(db):
    user = uuid.uuid4()
    _user(db, user)
    doc = _doc(db, user)
    up = _chunk(db, doc, user, 0, "lease roof", source="upload", tags=["a"])
    pa = _chunk(db, doc, user, 1, "lease roof", source="paste", tags=["a"])
    ids = lambda got: {c.chunk_id for c in got}  # noqa: E731
    assert ids(_search(db, user, "lease", source="upload")) == {up}
    assert ids(_search(db, user, "lease", source="paste", tags=["a"])) == {pa}
    assert _search(db, user, "lease", source="paste", tags=["b"]) == []


def test_hits_carry_source_and_tags(db):
    user = uuid.uuid4()
    _user(db, user)
    doc = _doc(db, user)
    _chunk(db, doc, user, 0, "lease roof", source="upload", tags=["a", "b"])
    got = _search(db, user, "lease")
    assert got[0].source == "upload" and got[0].tags == ["a", "b"]


def test_other_users_tagged_chunks_never_leak_through_the_tag_filter(db):
    a, b = uuid.uuid4(), uuid.uuid4()
    _user(db, a)
    _user(db, b)
    _chunk(db, _doc(db, a), a, 0, "lease roof", tags=["x"])
    theirs = _chunk(db, _doc(db, b), b, 0, "lease roof lease roof", tags=["x"])
    assert theirs not in {c.chunk_id for c in _search(db, a, "lease roof", tags=["x"])}


# --- ingest worker on Postgres ---------------------------------------------------------------


@pytest.fixture()
def session_factory():
    from app.db.session import SessionLocal

    return SessionLocal


@pytest.fixture()
def owner(session_factory):
    uid = uuid.uuid4()
    with session_factory() as db:
        db.execute(text("INSERT INTO users (id, email, hashed_password, is_active)"
                        " VALUES (:i, :e, 'x', true)"), {"i": uid, "e": f"{uid}@example.test"})
        db.commit()
    yield uid
    with session_factory() as db:
        db.execute(text("DELETE FROM users WHERE id = :i"), {"i": uid})
        db.commit()


def test_worker_writes_the_fields_on_every_chunk_and_is_idempotent(
    monkeypatch, session_factory, owner
):
    from app.models.chunk import DocumentChunk
    from app.models.document import Document
    from app.workers import ingest_worker as w

    monkeypatch.setattr(w, "chunk_text", lambda t: [p for p in t.split("|") if p.strip()])
    monkeypatch.setattr(w, "embed_texts", lambda ts: [[0.25] * 384 for _ in ts])
    with session_factory() as db:
        doc = Document(user_id=owner, case_id="C-1", title="t", raw_text="one|two|three",
                       status="pending", doc_metadata={}, tags=["lease", "roof"], source="upload")
        db.add(doc)
        db.commit()
        doc_id = doc.id
        version_before = db.execute(text("SELECT docs_version FROM users WHERE id = :i"),
                                    {"i": owner}).scalar()

    def check(expected_chunks=3):
        with session_factory() as db:
            rows = db.execute(select(DocumentChunk.permissions, DocumentChunk.tags,
                                     DocumentChunk.source)
                              .where(DocumentChunk.document_id == doc_id)).all()
        assert len(rows) == expected_chunks
        assert {(r[0], r[2]) for r in rows} == {("private", "upload")}
        assert all(list(r[1]) == ["lease", "roof"] for r in rows)

    assert w.process_document(doc_id) == "ingested"
    check()
    with session_factory() as db:
        assert db.execute(text("SELECT docs_version FROM users WHERE id = :i"),
                          {"i": owner}).scalar() == version_before + 1  # the finished ingest bumps
        db.execute(text("UPDATE documents SET status='processing',"
                        " updated_at = now() - interval '1 day' WHERE id = :i"), {"i": doc_id})
        db.commit()
    assert w.process_document(doc_id) == "ingested"  # redelivery
    check()


# --- documents API on Postgres -------------------------------------------------------------


@pytest.fixture()
def auth(client, monkeypatch):
    from app.api.routes import auth as auth_route
    from app.api.routes import documents as documents_route
    from app.db.session import SessionLocal
    from app.models.user import User

    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()

    async def fake_publish(_msg):
        return None

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    email = f"c1-{uuid.uuid4().hex}@example.com"
    assert client.post("/api/auth/register",
                       json={"email": email, "password": "supersecret"}).status_code == 201
    token = client.post("/api/auth/login",
                        data={"username": email, "password": "supersecret"}).json()["access_token"]
    yield {"email": email, "headers": {"Authorization": f"Bearer {token}"}}
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email == email))
        db.commit()


def _pdf_bytes() -> bytes:
    import fitz

    d = fitz.open()
    d.new_page().insert_text((72, 72), "legal text of a judgment")
    data = d.tobytes()
    d.close()
    return data


def test_api_round_trip_tags_source_and_docs_version_bump(client, auth, session_factory):
    from app.models.document import Document
    from app.models.user import User

    def version():
        with session_factory() as db:
            return db.execute(select(User.docs_version).where(User.email == auth["email"])).scalar_one()

    v0 = version()
    r = client.post("/api/documents", headers=auth["headers"],
                    json={"title": "Pasted", "raw_text": "hello", "tags": ["Lease", "lease", "Roof"]})
    assert r.status_code == 201, r.text
    assert r.json()["tags"] == ["lease", "roof"] and r.json()["source"] == "paste"
    assert version() == v0 + 1  # a document with tags is a document change like any other

    up = client.post("/api/documents/upload", headers=auth["headers"],
                     data={"title": "Pdf", "tags": ["Appeal"]},
                     files={"file": ("a.pdf", _pdf_bytes(), "application/pdf")})
    assert up.status_code == 201, up.text
    assert up.json()["tags"] == ["appeal"] and up.json()["source"] == "upload"
    assert version() == v0 + 2

    listed = {d["title"]: d for d in client.get("/api/documents", headers=auth["headers"]).json()}
    assert listed["Pasted"]["tags"] == ["lease", "roof"] and listed["Pasted"]["source"] == "paste"
    assert listed["Pdf"]["tags"] == ["appeal"] and listed["Pdf"]["source"] == "upload"
    one = client.get(f"/api/documents/{listed['Pdf']['id']}", headers=auth["headers"]).json()
    assert one["tags"] == ["appeal"]
    with session_factory() as db:
        row = db.get(Document, uuid.UUID(listed["Pdf"]["id"]))
        assert row.permissions == "private" and row.tags == ["appeal"] and row.source == "upload"


def test_case_detail_lists_tags_and_source(client, auth):
    client.post("/api/documents", headers=auth["headers"],
                json={"title": "In case", "raw_text": "x", "case_id": "CASE-C1", "tags": ["T1"]})
    r = client.get("/api/cases/CASE-C1", headers=auth["headers"])
    assert r.status_code == 200
    doc = r.json()["documents"][0]
    assert doc["tags"] == ["t1"] and doc["source"] == "paste"
