"""permissions, tags and source on documents and chunks (CC-034, ticket C1)

Adds three columns to BOTH `documents` (set when the document is created) and `document_chunks`
(copied from the document by the ingest worker):

- `permissions` varchar(16) NOT NULL DEFAULT 'private', CHECK in ('private'). Private to the owner is
  the only value today; retrieval enforces it in SQL. A later multi-user model extends the CHECK
  and the SQL clause together.
- `tags` text[] NOT NULL DEFAULT '{}' (GIN index `ix_chunks_tags` on chunks, for the tag filter).
- `source` varchar(16) NOT NULL DEFAULT 'paste', CHECK in ('upload', 'paste').

Backfill of existing rows: permissions = 'private' and tags = '{}' (the column defaults);
source = 'upload' for a document that is a PDF (`mime_type = 'application/pdf'` or a source
filename ending in `.pdf`, any case) and 'paste' for every other document; each chunk takes the
source of its document. Existing data is kept. The constant defaults let PostgreSQL add the
columns without rewriting the table; the chunk `source` backfill rewrites only the chunks of PDF
documents.

Downgrade drops the index, the checks and the columns (the three values are lost; chunks and
documents are untouched).

Revision ID: 0007_chunk_metadata
Revises: 0006_users_docs_version
Create Date: 2026-12-20 18:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_chunk_metadata"
down_revision: str | None = "0006_users_docs_version"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("documents", "document_chunks")
PREFIX = {"documents": "ck_documents", "document_chunks": "ck_chunks"}


def upgrade() -> None:
    for table in TABLES:
        op.add_column(
            table,
            sa.Column("permissions", sa.String(16), nullable=False, server_default="private"),
        )
        op.add_column(
            table,
            sa.Column(
                "tags", sa.ARRAY(sa.Text()), nullable=False, server_default=sa.text("'{}'")
            ),
        )
        op.add_column(
            table, sa.Column("source", sa.String(16), nullable=False, server_default="paste")
        )

    op.execute(
        """
        UPDATE documents
        SET source = 'upload'
        WHERE mime_type = 'application/pdf' OR lower(source_filename) LIKE '%.pdf'
        """
    )
    op.execute(
        """
        UPDATE document_chunks c
        SET source = d.source
        FROM documents d
        WHERE d.id = c.document_id AND d.source <> c.source
        """
    )

    for table in TABLES:
        op.create_check_constraint(
            f"{PREFIX[table]}_permissions", table, "permissions IN ('private')"
        )
        op.create_check_constraint(
            f"{PREFIX[table]}_source", table, "source IN ('upload', 'paste')"
        )
    op.create_index("ix_chunks_tags", "document_chunks", ["tags"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index("ix_chunks_tags", table_name="document_chunks")
    for table in TABLES:
        op.drop_constraint(f"{PREFIX[table]}_source", table, type_="check")
        op.drop_constraint(f"{PREFIX[table]}_permissions", table, type_="check")
        op.drop_column(table, "source")
        op.drop_column(table, "tags")
        op.drop_column(table, "permissions")
