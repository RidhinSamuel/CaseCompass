"""Hybrid retrieval: dense vector search + BM25 keyword search, fused with
Reciprocal Rank Fusion, then re-ranked by a cross-encoder.

Isolation contract:
    Every query MUST include `user_id`. Both branches filter on it in SQL, so no
    result - and no BM25 corpus statistic - ever comes from another user's
    documents. They also require `permissions = 'private'` (CC-034): a chunk with
    any other permission value is never returned, never ranked and never counted
    in N, df or the average length. Today every chunk is private and owned by its
    user, so this changes nothing; it is the hook for a later sharing model.
    The optional `tags` (any-of) and `source` filters sit in the same clause, so
    they too apply inside both branches and to the BM25 statistics (like `case_id`).

Pipeline (one SQL round trip for both branches):
    1. Dense: top RETRIEVAL_CANDIDATES chunks by pgvector cosine distance
       (HNSW index; `hnsw.ef_search` is raised for the query because the
       user_id filter is applied after the index scan).
    2. BM25: Okapi BM25 computed in SQL over PostgreSQL `english` lexemes
       (stemmed, stop words removed) from the stored `content_tsv` column.
       A chunk is a candidate if it contains ANY query lexeme (OR semantics).
       Corpus statistics (N, average length, document frequency) are computed
       at query time over the user's chunks (and the case, if `case_id` is
       given):
           idf(t)  = ln(1 + (N - df + 0.5) / (df + 0.5))           (Lucene form)
           score   = sum_t idf(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len / avglen))
       with k1 = BM25_K1 (1.2), b = BM25_B (0.75); tf = occurrences of the
       lexeme in the chunk, len = lexeme count of the chunk.
    3. Fusion: RRF over the two ranked lists (see services/fusion.py); a chunk
       found by only one branch is kept.
    4. Re-rank: the top RERANK_CANDIDATES fused chunks are scored by a
       cross-encoder (services/reranker.py); the best `top_k` are returned.

Returned `score` is in [0, 1]: sigmoid of the cross-encoder logit when the
re-ranker ran, otherwise the RRF score divided by its maximum possible value
(rank 1 in both branches).
"""
import logging
import math
import uuid
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.fusion import rrf
from app.services.reranker import rerank

log = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    content: str
    score: float
    case_id: str | None
    chunk_index: int
    # Diagnostics: position in each branch (1-based, None if not found there)
    # and the raw cross-encoder logit (None if re-ranking did not run).
    vector_rank: int | None = None
    bm25_rank: int | None = None
    rerank_score: float | None = None
    # CC-034: the chunk's origin (`upload` / `paste`) and tags.
    source: str | None = None
    tags: list[str] = field(default_factory=list)


_SCOPE = (
    "c.user_id = :user_id AND c.permissions = 'private'"
    " AND (CAST(:case_id AS TEXT) IS NULL OR c.case_id = CAST(:case_id AS TEXT))"
    " AND (CAST(:source AS TEXT) IS NULL OR c.source = CAST(:source AS TEXT))"
    " AND (CAST(:tags AS TEXT[]) IS NULL OR c.tags && CAST(:tags AS TEXT[]))"
)

_CANDIDATES_SQL = text(
    f"""
    WITH vec AS (
        SELECT id, row_number() OVER (ORDER BY dist, id) AS vec_rank
        FROM (
            SELECT c.id, c.embedding <=> CAST(:qvec AS vector) AS dist
            FROM document_chunks c
            WHERE {_SCOPE}
            ORDER BY c.embedding <=> CAST(:qvec AS vector)
            LIMIT :n
        ) nearest
    ),
    qlex AS (
        SELECT DISTINCT lexeme FROM unnest(to_tsvector('english', :qtext))
    ),
    qry AS (
        -- OR of the query's lexemes. They are already normalised, and
        -- quote_literal keeps tsquery syntax characters inert.
        SELECT string_agg(quote_literal(lexeme), ' | ')::tsquery AS q FROM qlex
    ),
    stats AS (
        SELECT count(*)::float AS n, avg(c.content_len)::float AS avglen
        FROM document_chunks c
        WHERE {_SCOPE}
    ),
    hits AS (
        SELECT c.id, c.content_len, t.lexeme,
               COALESCE(array_length(t.positions, 1), 1) AS tf
        FROM document_chunks c
        CROSS JOIN qry
        CROSS JOIN LATERAL unnest(c.content_tsv) AS t
        WHERE {_SCOPE}
          AND c.content_tsv @@ qry.q
          AND t.lexeme IN (SELECT lexeme FROM qlex)
    ),
    df AS (
        SELECT lexeme, count(*)::float AS df FROM hits GROUP BY lexeme
    ),
    bm25 AS (
        SELECT h.id,
               sum(
                   ln(1 + (s.n - d.df + 0.5) / (d.df + 0.5))
                   * h.tf * (:k1 + 1)
                   / (h.tf + :k1 * (1 - :b + :b * h.content_len / NULLIF(s.avglen, 0)))
               ) AS score
        FROM hits h
        JOIN df d USING (lexeme)
        CROSS JOIN stats s
        GROUP BY h.id
    ),
    bm AS (
        SELECT id, score, row_number() OVER (ORDER BY score DESC, id) AS bm25_rank
        FROM bm25
        ORDER BY score DESC, id
        LIMIT :n
    )
    SELECT c.id AS chunk_id, c.document_id, d.title AS document_title, c.content,
           c.case_id, c.chunk_index, c.source, c.tags, vec.vec_rank, bm.bm25_rank
    FROM (SELECT id FROM vec UNION SELECT id FROM bm) ids
    JOIN document_chunks c ON c.id = ids.id
    JOIN documents d ON d.id = c.document_id
    LEFT JOIN vec ON vec.id = c.id
    LEFT JOIN bm ON bm.id = c.id
    """
)


def retrieve_candidates(
    db: Session,
    *,
    user_id: uuid.UUID,
    query_text: str,
    query_embedding: list[float],
    case_id: str | None = None,
    candidates: int | None = None,
    tags: list[str] | None = None,
    source: str | None = None,
) -> list[RetrievedChunk]:
    """Both branches' candidates (union), each tagged with its branch ranks.

    `tags` (any-of, already normalised) and `source` are optional filters; an empty `tags`
    list means no filter. The order of the returned list is unspecified; use the rank fields.
    """
    n = candidates or settings.retrieval_candidates
    # Transaction-local: widen the HNSW search so the post-scan user filter
    # still leaves `n` rows.
    db.execute(
        text("SELECT set_config('hnsw.ef_search', :ef, true)"),
        {"ef": str(max(settings.hnsw_ef_search, n))},
    )
    rows = db.execute(
        _CANDIDATES_SQL,
        {
            # pgvector's text format: "[0.1,0.2,...]"
            "qvec": "[" + ",".join(f"{x:.8f}" for x in query_embedding) + "]",
            "qtext": query_text,
            "user_id": user_id,
            "case_id": case_id,
            "tags": list(tags) if tags else None,
            "source": source,
            "n": n,
            "k1": settings.bm25_k1,
            "b": settings.bm25_b,
        },
    ).mappings().all()
    return [
        RetrievedChunk(
            chunk_id=r["chunk_id"],
            document_id=r["document_id"],
            document_title=r["document_title"],
            content=r["content"],
            score=0.0,
            case_id=r["case_id"],
            chunk_index=r["chunk_index"],
            vector_rank=r["vec_rank"],
            bm25_rank=r["bm25_rank"],
            source=r["source"],
            tags=list(r["tags"] or []),
        )
        for r in rows
    ]


def fuse(chunks: list[RetrievedChunk], branches: tuple[str, ...] = ("vector", "bm25"),
         k: int | None = None) -> list[RetrievedChunk]:
    """Order candidates by RRF over the chosen branches; sets a [0, 1] score."""
    k = k or settings.rrf_k
    by_id = {c.chunk_id: c for c in chunks}
    lists = []
    for branch in branches:
        attr = f"{branch}_rank"
        ranked = sorted((c for c in chunks if getattr(c, attr) is not None),
                        key=lambda c: getattr(c, attr))
        lists.append([c.chunk_id for c in ranked])
    best_possible = len(branches) / (k + 1)
    out = []
    for chunk_id, s in rrf(lists, k=k):
        c = by_id[chunk_id]
        c.score = s / best_possible
        out.append(c)
    return out


def apply_rerank(query_text: str, chunks: list[RetrievedChunk],
                 candidates: int | None = None) -> list[RetrievedChunk]:
    """Re-score the first `candidates` chunks with the cross-encoder.

    On re-ranker failure the input order is returned unchanged.
    """
    head = chunks[: candidates or settings.rerank_candidates]
    scores = rerank(query_text, [c.content for c in head])
    if scores is None:
        return chunks
    for c, s in zip(head, scores, strict=True):
        c.rerank_score = s
        c.score = 1 / (1 + math.exp(-s))
    return sorted(head, key=lambda c: c.rerank_score, reverse=True)


def hybrid_search(
    db: Session,
    *,
    user_id: uuid.UUID,
    query_text: str,
    query_embedding: list[float],
    case_id: str | None = None,
    top_k: int = 5,
    tags: list[str] | None = None,
    source: str | None = None,
) -> list[RetrievedChunk]:
    """Run hybrid retrieval scoped to a single user; returns the best `top_k`."""
    candidates = retrieve_candidates(
        db, user_id=user_id, query_text=query_text,
        query_embedding=query_embedding, case_id=case_id, tags=tags, source=source,
    )
    ranked = fuse(candidates)
    if settings.rerank_enabled:
        ranked = apply_rerank(query_text, ranked)
    log.debug("Hybrid search: user=%s candidates=%d", user_id, len(candidates))
    return ranked[:top_k]
