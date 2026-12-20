# B2 independent retest evidence (fixes for T-B2-1..5)

Branch `retest/B2` (from `ticket/B2-cases-and-pages` at `4d091db`), 2026-12-20.

## Setup

- Backend `uvicorn app.main:app` on local Postgres 16 + pgvector after `alembic upgrade head`,
  local Redis and RabbitMQ (no worker, so documents stay `pending`). Vite dev server proxying
  `/api`, `CORS_ORIGINS=http://localhost:5173`.
- Headless Chromium through Playwright, viewport 1280 x 860, JPEG screenshots (quality 72,
  width 1280). axe-core 4.14.1 injected into the rendered pages, rules `wcag2a`, `wcag2aa`,
  `wcag21a`, `wcag21aa`, `best-practice`.

## Results

| Check | Result |
|---|---|
| Theme radios, Tab through the Settings page | One stop for the group (the checked radio), then out of the page; the unchecked radio has `tabIndex -1` |
| ArrowRight / ArrowDown, ArrowLeft / ArrowUp | Move choice and focus to the other radio, wrapping in both directions; `data-theme` and `localStorage["casecompass.theme"]` follow |
| Home / End, Space on the checked radio | No change (two radios, nothing to do) |
| Focus ring | `:focus-visible` true, `outline: solid 2px rgb(96, 165, 250)` (`01`, `02`) |
| Reload after choosing by arrow key | Theme kept |
| axe-core on Settings, Dashboard, Case detail, light and dark | 0 violations on all six (`03`, `04-*`) |
| Dashboard, `GET /api/cases` forced to `500` | Error with Retry, real counts (`2`) and recent documents, no "No cases yet" (`05-dashboard-cases-failing-dark.jpg`) |
| Dashboard, `GET /api/documents` forced to `500` | Error with Retry, case card shown, counts and "View all" show `–`, no "No documents uploaded yet" (`05-dashboard-documents-failing-dark.jpg`) |
| Document created with `case_id` NBSP + tab | Stored as no case; shown as "No case", no case card |

API probes (same server): NUL in the case path gives `404`; NUL in `case_id` on JSON create,
upload and search gives `422`; NUL in `title`, `raw_text`, `metadata` or the search query
still gives `500` (T-B2-6). Unicode spaces are stored as no case; zero-width-only ids are kept
(T-B2-8). Regression tests: `backend/tests/functional/test_b2_retest_db.py`, the
`B2 retest` block in `frontend/tests/B2.tester.test.tsx`.
