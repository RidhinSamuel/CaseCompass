"""unique (document_id, chunk_index) on document_chunks

Makes ingestion idempotent at the database level: a redelivered job cannot
leave two chunks with the same index for one document. Existing duplicates
(left by earlier redeliveries) are removed first, keeping one row per index,
and `documents.chunk_count` is recomputed for ready documents so it matches.

Downgrade only drops the constraint; removed duplicate rows are not restored.

Revision ID: 0004_unique_chunk_index
Revises: 0003_bm25_columns
Create Date: 2026-12-20 00:00:00
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0004_unique_chunk_index"
down_revision: str | None = "0003_bm25_columns"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONSTRAINT = "uq_chunks_document_chunk_index"


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM document_chunks a
        USING document_chunks b
        WHERE a.document_id = b.document_id
          AND a.chunk_index = b.chunk_index
          AND a.ctid > b.ctid
        """
    )
    op.execute(
        """
        UPDATE documents d
        SET chunk_count = c.n
        FROM (
            SELECT document_id, count(*) AS n FROM document_chunks GROUP BY document_id
        ) c
        WHERE c.document_id = d.id AND d.status = 'ready' AND d.chunk_count <> c.n
        """
    )
    op.create_unique_constraint(CONSTRAINT, "document_chunks", ["document_id", "chunk_index"])


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, "document_chunks", type_="unique")
