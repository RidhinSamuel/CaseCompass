"""users.docs_version: the per-user documents version used by the query cache

The query cache (Redis) used to keep this version itself, so a failed Redis write (circuit
breaker open, memory full with `noeviction`) lost an invalidation and a deleted document's text
could be served from a cached answer (T-B1-2). The version now lives in Postgres and is bumped in
the same transaction as the document change; Redis only stores the cached answers.

Revision ID: 0006_users_docs_version
Revises: 0005_refresh_tokens
Create Date: 2026-12-20 12:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_users_docs_version"
down_revision: str | None = "0005_refresh_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Constant default: PostgreSQL adds the column without rewriting the table.
    op.add_column(
        "users",
        sa.Column("docs_version", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    op.drop_column("users", "docs_version")
