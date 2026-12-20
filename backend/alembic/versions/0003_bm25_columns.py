"""stored tsvector + lexeme count on chunks, for BM25 keyword scoring

BM25 needs, per chunk, the term frequencies (positions in the tsvector) and the
document length in lexemes. Both are generated columns, so the ingest worker
does not change and deleted chunks take their statistics with them.

- content_tsv: to_tsvector('english', content), with its own GIN index
  (replaces the expression index ix_chunks_content_fts from 0001).
- content_len: number of lexeme occurrences in content_tsv.
- ix_chunks_user_case_len: (user_id, case_id) INCLUDE (content_len), so the
  per-user N and average length come from an index-only scan.

Revision ID: 0003_bm25_columns
Revises: 0002_hnsw_vector_index
Create Date: 2026-12-12 00:00:00
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0003_bm25_columns"
down_revision: str | None = "0002_hnsw_vector_index"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION tsvector_lexeme_count(tsv tsvector) RETURNS integer
        LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
            SELECT COALESCE(SUM(COALESCE(array_length(positions, 1), 1)), 0)::integer
            FROM unnest(tsv)
        $$
        """
    )
    op.execute(
        "ALTER TABLE document_chunks ADD COLUMN content_tsv tsvector "
        "GENERATED ALWAYS AS (to_tsvector('english', content)) STORED"
    )
    op.execute(
        "ALTER TABLE document_chunks ADD COLUMN content_len integer "
        "GENERATED ALWAYS AS (tsvector_lexeme_count(to_tsvector('english', content))) STORED"
    )
    op.execute("DROP INDEX IF EXISTS ix_chunks_content_fts")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_chunks_content_tsv "
        "ON document_chunks USING GIN (content_tsv)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_chunks_user_case_len "
        "ON document_chunks (user_id, case_id) INCLUDE (content_len)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_user_case_len")
    op.execute("DROP INDEX IF EXISTS ix_chunks_content_tsv")
    op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS content_len")
    op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS content_tsv")
    op.execute("DROP FUNCTION IF EXISTS tsvector_lexeme_count(tsvector)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_chunks_content_fts "
        "ON document_chunks USING GIN (to_tsvector('english', content))"
    )
