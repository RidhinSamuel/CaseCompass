"""B1 retest: migration 0006 (users.docs_version) on a database that already holds data.

Creates database `cc_b1_mig`, migrates it to 0005, fills it with N_USERS users and documents,
then: upgrade to 0006 (timed), check defaults / NOT NULL / data kept, downgrade (data kept),
upgrade again, and the locking behaviour while another transaction has read `users`.
Run from backend/:  uv run python ../docs/test-evidence/B1-retest/migration_check.py
"""
import os
import subprocess
import threading
import time

import psycopg

N_USERS, N_DOCS = 200_000, 2_000
ADMIN = "postgresql://postgres:postgres@localhost:5432/postgres"
DB = "postgresql://postgres:postgres@localhost:5432/cc_b1_mig"
ENV = {**os.environ, "DATABASE_URL": DB.replace("postgresql://", "postgresql+psycopg://")}


def alembic(*args):
    t = time.perf_counter()
    out = subprocess.run(["uv", "run", "alembic", *args], env=ENV, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return (time.perf_counter() - t) * 1000, out


def q(sql, *a):
    with psycopg.connect(DB) as c:
        return c.execute(sql, a).fetchall()


with psycopg.connect(ADMIN, autocommit=True) as c:
    c.execute("DROP DATABASE IF EXISTS cc_b1_mig")
    c.execute("CREATE DATABASE cc_b1_mig")
with psycopg.connect(DB, autocommit=True) as c:
    c.execute("CREATE EXTENSION IF NOT EXISTS vector")
alembic("upgrade", "0005_refresh_tokens")
with psycopg.connect(DB) as c:
    c.execute("INSERT INTO users (id, email, hashed_password, is_active, created_at, updated_at) "
              "SELECT gen_random_uuid(), 'u' || g || '@example.com', 'x', true, now(), now() "
              "FROM generate_series(1, %s) g", (N_USERS,))
    c.execute("INSERT INTO documents (id, user_id, title, raw_text, status, chunk_count, "
              "doc_metadata, created_at, updated_at) "
              "SELECT gen_random_uuid(), u.id, 'Doc', 'text ' || u.email, 'ready', 0, '{}', now(), now() "
              "FROM (SELECT id, email FROM users LIMIT %s) u", (N_DOCS,))
before = q("SELECT count(*), md5(string_agg(id::text || email, ',' ORDER BY id)) FROM users")[0]
docs_before = q("SELECT count(*) FROM documents")[0][0]
size = q("SELECT pg_size_pretty(pg_total_relation_size('users'))")[0][0]
print(f"filled: {before[0]} users ({size}), {docs_before} documents")

ms, _ = alembic("upgrade", "head")
print(f"upgrade 0005 -> 0006: {ms:.0f} ms wall (includes uv/alembic start-up)")
print("heads:", alembic("heads")[1].stdout.strip())
print("column:", q("SELECT data_type, is_nullable, column_default FROM information_schema.columns "
                    "WHERE table_name='users' AND column_name='docs_version'"))
print("values:", q("SELECT docs_version, count(*) FROM users GROUP BY 1"))
print("users unchanged:", q("SELECT count(*), md5(string_agg(id::text || email, ',' ORDER BY id)) "
                             "FROM users")[0] == before, "documents:", q("SELECT count(*) FROM documents")[0][0])
print("table rewritten? relfilenode before/after is checked below on a second round trip")

ms, _ = alembic("downgrade", "0005_refresh_tokens")
cols = [r[0] for r in q("SELECT column_name FROM information_schema.columns WHERE table_name='users'")]
print(f"downgrade: {ms:.0f} ms; docs_version present: {'docs_version' in cols}; users kept:",
      q("SELECT count(*), md5(string_agg(id::text || email, ',' ORDER BY id)) FROM users")[0] == before,
      "documents:", q("SELECT count(*) FROM documents")[0][0])
node0 = q("SELECT relfilenode FROM pg_class WHERE relname='users'")[0][0]
ms, _ = alembic("upgrade", "head")
node1 = q("SELECT relfilenode FROM pg_class WHERE relname='users'")[0][0]
print(f"upgrade again: {ms:.0f} ms; table rewritten: {node0 != node1}")

# Locking: a transaction that has read `users` and stays open (a long request, a report).
alembic("downgrade", "0005_refresh_tokens")
holder = psycopg.connect(DB)
holder.execute("SELECT count(*) FROM users").fetchall()  # ACCESS SHARE held until commit
result = {}


def migrate():
    result["ms"], result["out"] = alembic("upgrade", "head")


t = threading.Thread(target=migrate)
t.start()
time.sleep(4)
waiting = q("SELECT count(*) FROM pg_stat_activity WHERE datname='cc_b1_mig' AND wait_event_type='Lock'")[0][0]
with psycopg.connect(DB) as other:  # a normal request (login loads the user row) arrives now
    other.execute("SET statement_timeout = '2s'")
    t0 = time.perf_counter()
    try:
        other.execute("SELECT id FROM users LIMIT 1").fetchall()
        blocked = f"not blocked ({(time.perf_counter() - t0) * 1000:.0f} ms)"
    except psycopg.errors.QueryCanceled:
        blocked = "BLOCKED for 2 s (statement_timeout), queued behind the migration's lock"
print(f"while an open transaction has read users: sessions waiting on a lock = {waiting}; "
      f"a new SELECT on users: {blocked}")
holder.commit()
holder.close()
t.join(60)
print(f"migration finished {result['ms']:.0f} ms after it started (it waited for the open transaction)")
