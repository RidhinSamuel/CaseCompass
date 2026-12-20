"""Functional: BM25 in SQL, RRF candidates and user isolation, on real Postgres.

Needs a migrated database (alembic upgrade head). Everything runs in one
transaction that is rolled back, so the database is left unchanged.
"""
import math
import os
import uuid

import pytest
from sqlalchemy import text

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]

DOCS_A = [
    "The contractor abandoned the construction site and the owner sued for breach.",
    "Liquidated damages of five hundred dollars per day were claimed for delay.",
    "The lease required the landlord to repair the roof within thirty days.",
    "Force majeure excused the delay caused by the pandemic lockdown.",
]
DOCS_B = ["Liquidated damages liquidated damages liquidated damages everywhere."] * 5


def _vec(i: int) -> str:
    v = [0.0] * 384
    v[i % 384] = 1.0
    return "[" + ",".join(map(str, v)) + "]"


@pytest.fixture()
def db():
    from app.db.session import SessionLocal

    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _seed(db, user_id, texts, case_id=None, offset=0):
    db.execute(text("INSERT INTO users (id, email, hashed_password, is_active, created_at,"
                    " updated_at) VALUES (:id, :e, 'x', true, now(), now())"),
               {"id": user_id, "e": f"{user_id}@t.local"})
    doc = uuid.uuid4()
    db.execute(text("INSERT INTO documents (id, user_id, case_id, title, raw_text, status,"
                    " chunk_count, doc_metadata, created_at, updated_at) VALUES"
                    " (:id, :u, :c, 't', 'x', 'ready', 0, '{}', now(), now())"),
               {"id": doc, "u": user_id, "c": case_id})
    ids = []
    for i, t in enumerate(texts):
        cid = uuid.uuid4()
        ids.append(cid)
        db.execute(text("INSERT INTO document_chunks (id, document_id, user_id, case_id,"
                        " chunk_index, content, embedding, chunk_metadata, created_at,"
                        " updated_at) VALUES (:id, :d, :u, :c, :i, :t, CAST(:e AS vector),"
                        " '{}', now(), now())"),
                   {"id": cid, "d": doc, "u": user_id, "c": case_id, "i": i, "t": t,
                    "e": _vec(i + offset)})
    return ids


def _reference_bm25(db, user_id, query, k1=1.2, b=0.75):
    """Okapi BM25 in Python over the same Postgres lexemes."""
    qlex = {r[0] for r in db.execute(
        text("SELECT lexeme FROM unnest(to_tsvector('english', :q))"), {"q": query})}
    docs = {}
    for cid, in db.execute(text("SELECT id FROM document_chunks WHERE user_id = :u"),
                           {"u": user_id}):
        tf = {lx: len(pos or [1]) for lx, pos in db.execute(text(
            "SELECT lexeme, positions FROM unnest((SELECT content_tsv FROM document_chunks"
            " WHERE id = :id))"), {"id": cid})}
        docs[cid] = tf
    n = len(docs)
    avg = sum(sum(tf.values()) for tf in docs.values()) / n
    df = {t: sum(1 for tf in docs.values() if t in tf) for t in qlex}
    scores = {}
    for cid, tf in docs.items():
        length = sum(tf.values())
        s = sum(math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * length / avg))
                for t in qlex if t in tf)
        if s > 0:
            scores[cid] = s
    return scores


def test_bm25_ranking_matches_reference_and_ignores_other_users(db):
    from app.services.hybrid_search import retrieve_candidates

    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    _seed(db, user_a, DOCS_A)
    _seed(db, user_b, DOCS_B, offset=10)  # would change df/N if statistics leaked
    query = "liquidated damages claimed for the contractor's delay"

    ref = _reference_bm25(db, user_a, query)
    got = retrieve_candidates(db, user_id=user_a, query_text=query,
                              query_embedding=[1.0] + [0.0] * 383)
    bm25_order = [c.chunk_id for c in sorted(
        (c for c in got if c.bm25_rank), key=lambda c: c.bm25_rank)]
    assert bm25_order == sorted(ref, key=ref.get, reverse=True)
    # User B's chunks never appear.
    all_a = {r[0] for r in db.execute(
        text("SELECT id FROM document_chunks WHERE user_id = :u"), {"u": user_a})}
    assert {c.chunk_id for c in got} <= all_a


def test_long_question_matches_with_any_term(db):
    from app.services.hybrid_search import retrieve_candidates

    user = uuid.uuid4()
    ids = _seed(db, user, DOCS_A)
    got = retrieve_candidates(
        db, user_id=user,
        query_text="was the landlord obliged to fix the roof quickly under the lease terms",
        query_embedding=[0.0] * 383 + [1.0])
    top_bm25 = min((c for c in got if c.bm25_rank), key=lambda c: c.bm25_rank)
    assert top_bm25.chunk_id == ids[2]


def test_keyword_only_hit_survives_fusion(db):
    from app.services.hybrid_search import fuse, retrieve_candidates

    user = uuid.uuid4()
    ids = _seed(db, user, DOCS_A)
    got = retrieve_candidates(db, user_id=user, query_text="pandemic lockdown",
                              query_embedding=[1.0] + [0.0] * 383, candidates=2)
    # Vector branch only returns 2 chunks; the force-majeure chunk (index 3) is
    # found by BM25 alone and must still be in the fused list.
    assert ids[3] in [c.chunk_id for c in fuse(got)]


def test_case_filter_scopes_both_branches(db):
    from app.services.hybrid_search import retrieve_candidates

    user = uuid.uuid4()
    _seed(db, user, DOCS_A[:2], case_id="CASE-1")
    got = retrieve_candidates(db, user_id=user, query_text="delay",
                              query_embedding=[1.0] + [0.0] * 383, case_id="CASE-2")
    assert got == []
