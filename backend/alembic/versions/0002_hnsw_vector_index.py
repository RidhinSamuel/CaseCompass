"""replace the IVFFlat vector index with HNSW

IVFFlat picks its cluster centres when the index is built; built on the empty
table by 0001, it never learns the data and recall degrades as chunks are
added. HNSW needs no training, stays accurate as data grows, and is supported
by pgvector >= 0.5 (including Neon).

Revision ID: 0002_hnsw_vector_index
Revises: 0001_initial
Create Date: 2026-12-10 00:00:00
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0002_hnsw_vector_index"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_ivfflat")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_chunks_embedding_ivfflat "
        "ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)"
    )
