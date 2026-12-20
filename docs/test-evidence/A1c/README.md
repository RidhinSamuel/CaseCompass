# Tester evidence: retest A1c (T-A1b-07, T-A1b-08)

Playwright (pre-installed Chromium, no trace) on 2026-12-20 against a local stack: API (`uvicorn`, Python 3.11, the Docker image's version) on Postgres 16 + pgvector, Vite dev server, no broker (the retry's publish fails and is logged; the document stays `pending`). One user with two rows written in the database: a `ready` document and a `failed` row whose `doc_metadata` is `{"x": <arrays nested 10,000 levels>, "ingest": {"code": "corrupt", "exhausted": true}}`, which Python's JSON decoder cannot read (`RecursionError`).

| File | Shows |
|---|---|
| `01-corrupt-row-before-retry.jpg` | The list loads (200 through the safe server-side read, `RecursionError` logged); the corrupt row shows its fixed sentence and a Retry button |
| `02-after-retry-pending.jpg` | Retry clicked: `POST /retry` 200, the row is `pending`, no "Retry failed" message (T-A1b-08 fixed). In the database: `status` `pending`, `doc_metadata` `{}`, raw text kept |
| `03-after-worker-ready.jpg` | The real ingest worker (local fastembed model) run on that row: `ready`, 1 chunk |

Screenshots are downscaled JPEGs (1280 px wide). The API and worker cases (depths 900 to 10,000, other user's row, non-failed rows, chunks kept, race) are in `backend/tests/functional/test_a1c_retest_db.py`.
