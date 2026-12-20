"""Frozen copy of the ORIGINAL retrieval (variant V0), so the baseline can still
be run after app/services/hybrid_search.py changes.

V0 = top-N by pgvector cosine + top-N by Postgres `ts_rank_cd` (plainto_tsquery,
all terms ANDed), combined as alpha*cosine + (1-alpha)*ts_rank_cd, LEFT JOINed
from the vector list (so keyword-only hits are dropped). N = TOP_K_VECTOR (10),
alpha = HYBRID_ALPHA (0.6) - the defaults the app shipped with.
"""
from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

V0_VEC_K = 10
V0_ALPHA = 0.6

_SQL = text(
    """
    WITH vec AS (
        SELECT c.id AS chunk_id, c.content,
               1 - (c.embedding <=> CAST(:qvec AS vector)) AS vec_score
        FROM document_chunks c
        WHERE c.user_id = :user_id
        ORDER BY c.embedding <=> CAST(:qvec AS vector)
        LIMIT :vec_k
    ),
    kw AS (
        SELECT c.id AS chunk_id,
               ts_rank_cd(to_tsvector('english', c.content),
                          plainto_tsquery('english', :qtext)) AS kw_score
        FROM document_chunks c
        WHERE c.user_id = :user_id
          AND to_tsvector('english', c.content) @@ plainto_tsquery('english', :qtext)
        ORDER BY kw_score DESC
        LIMIT :vec_k
    )
    SELECT v.chunk_id, v.content,
           (CAST(:alpha AS FLOAT) * v.vec_score)
             + ((1 - CAST(:alpha AS FLOAT)) * COALESCE(kw.kw_score, 0)) AS score
    FROM vec v LEFT JOIN kw ON kw.chunk_id = v.chunk_id
    ORDER BY score DESC
    LIMIT :top_k
    """
)


def v0_search(db: Session, user_id: uuid.UUID, query: str, qvec: list[float],
              top_k: int) -> list[tuple[str, str]]:
    rows = db.execute(_SQL, {
        "qvec": "[" + ",".join(f"{x:.8f}" for x in qvec) + "]",
        "qtext": query, "user_id": user_id, "vec_k": V0_VEC_K,
        "alpha": V0_ALPHA, "top_k": top_k,
    }).all()
    return [(str(r.chunk_id), r.content) for r in rows]
