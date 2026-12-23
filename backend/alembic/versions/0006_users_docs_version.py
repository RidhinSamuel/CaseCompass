"""users.docs_version: the per-user documents version used by the query cache

The query cache (Redis) used to keep this version itself, so a failed Redis write (circuit
breaker open, memory full with `noeviction`) lost an invalidation and a deleted document's text
could be served from a cached answer (T-B1-2). The version now lives in Postgres and is bumped in
the same transaction as the document change; Redis only stores the cached answers.

`ADD COLUMN` with a constant default needs a short ACCESS EXCLUSIVE lock on `users`. Without a
limit, a long-running transaction that holds any lock on `users` would make this migration wait
and, behind it, every login and request that touches `users` queue (a lock queue). The lock wait
is therefore capped (`lock_timeout`, 10 s, for this transaction only): the migration fails fast
and can simply be run again.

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
    # `SET LOCAL` lasts for this migration's transaction only.
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Constant default: PostgreSQL adds the column without rewriting the table.
    op.add_column(
        "users",
        sa.Column("docs_version", sa.BigInteger(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.drop_column("users", "docs_version")
