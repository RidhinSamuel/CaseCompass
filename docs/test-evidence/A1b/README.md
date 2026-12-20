# Tester evidence: batch A1b (worker edge cases)

Playwright (pre-installed Chromium) against a local stack on 2026-12-20: API (`uvicorn`), the real ingest worker (local fastembed model, in-worker sweeper every 30 s, `PROCESSING_TIMEOUT_SECONDS=60`), Vite dev server, Postgres 16 + pgvector and a private RabbitMQ node. Four text documents were uploaded through the API and ingested by the worker (`ready`), then changed in the database:

- B: set to `failed` with a raw error containing a password, a path and "Traceback" (`code` `error`).
- C: set to `processing` with `attempts` 3 and an old `updated_at`; the live sweeper failed it (`code` `timeout`).
- D: set to `pending` with a 5000-digit `attempts` and an old `updated_at`; the live sweeper failed it alone (`code` `corrupt`).

| File | Shows |
|---|---|
| `01-before-sweep.jpg` | Before the sweep the corrupt row makes `GET /api/documents` return 500, and the page wrongly says "No documents uploaded yet" (defects T-A1b-02, T-A1b-06) |
| `02-failed-reasons.jpg` | After the sweep: list API 200, each failed document shows its fixed sentence; no raw error text in the API response or the page |
| `03-xss-escaped.jpg` | API response rewritten in the browser so `failure_reason` holds `<img onerror>` and `<script>`: shown as text, nothing executed, no `<img>` element created |

Also checked in the same run: a second user gets 404 for the failed document and an empty list. Screenshots are downscaled JPEGs (1280 px wide).

## Retest of T-A1b-01..06 (branch `retest/A1b`)

Playwright (pre-installed Chromium, no trace) against a local stack on 2026-12-20: API (`uvicorn`) on Postgres 16 + pgvector, Vite dev server, no broker (uploads not needed). One user with two rows inserted in the database: a `ready` document and a `failed` row whose `doc_metadata` holds a 5000-digit `page_count` and `ingest.code` `corrupt`.

| File | Shows |
|---|---|
| `04-list-error-retry.jpg` | `GET /api/documents` blocked in the browser (network abort; a 500 gave the same view): "Could not load your documents" with a Retry button, no "No documents uploaded yet" (T-A1b-06 fixed). The header still reads "(0)" |
| `05-after-retry-list.jpg` | Route unblocked, Retry clicked: the list loads, including the undecodable row through the safe server-side read with its fixed sentence (T-A1b-02 fixed for this case) |
| `06-retry-corrupt-row-500.jpg` | Retry on that corrupt row: the API returns 500 and the page shows "Retry failed: Internal server error" (new defect T-A1b-08; fixed and verified in `../A1c/`) |
