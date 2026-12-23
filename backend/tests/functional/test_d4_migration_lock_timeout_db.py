"""D4: migration 0006 gives up after its lock wait instead of queueing behind another
transaction (and every request behind it) for ever. Real Postgres, its own throw-away database."""
import os
import time

import pytest
from sqlalchemy import create_engine, text

from tests.functional.test_c1_chunk_metadata_db import (  # noqa: F401
    BACKEND,
    _alembic,
    needs_db,
    scratch_db,
)

pytestmark = [pytest.mark.functional, needs_db]


def test_migration_0006_fails_fast_when_users_is_locked_and_can_be_run_again(scratch_db):  # noqa: F811
    import subprocess
    import sys

    _alembic(scratch_db, "upgrade", "0005_refresh_tokens")
    engine = create_engine(scratch_db)
    holder = engine.connect()
    holder.execute(text("BEGIN"))
    holder.execute(text("LOCK TABLE users IN ACCESS SHARE MODE"))  # a long reader of `users`
    started = time.monotonic()
    done = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "0006_users_docs_version"], cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": scratch_db}, capture_output=True, text=True, timeout=120,
    )
    waited = time.monotonic() - started
    assert done.returncode != 0 and "lock timeout" in (done.stdout + done.stderr).lower()
    assert waited < 40  # the wait is capped at 10 s, not unbounded
    holder.execute(text("ROLLBACK"))
    holder.close()
    # nothing was half applied: the same command now succeeds
    _alembic(scratch_db, "upgrade", "0006_users_docs_version")
    with engine.connect() as conn:
        cols = {r[0] for r in conn.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'users'"))}
    assert "docs_version" in cols
    engine.dispose()
