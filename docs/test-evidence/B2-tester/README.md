# B2 independent tester evidence (Dashboard, Case detail, Settings and theme)

Branch `test/B2` (from `ticket/B2-cases-and-pages`), 2026-12-20.

## Setup of the browser run

- Real backend (`uvicorn app.main:app`) on Postgres 16 + pgvector after `alembic upgrade head`,
  real RabbitMQ 3 broker and the real ingest worker (`python -m app.workers.ingest_worker`),
  Vite dev server proxying `/api`. Headless Chromium through Playwright, viewport 1280 x 900
  and 390 x 844, device scale 1; JPEG screenshots (quality 70, width 1280 or 390).
- Embeddings: the cached local model (`sentence-transformers/all-MiniLM-L6-v2`, fastembed ONNX).
  Re-ranker turned off (`RERANK_ENABLED=false`, its model is not cached here). The answer came
  from the configured live LLM (a key was present in the environment).
- Accessibility: axe-core 4.14.1 injected into the rendered pages, rules `wcag2a`, `wcag2aa`,
  `wcag21a`, `wcag21aa`, `best-practice`.

## Results

| Check | Result |
|---|---|
| Register, upload a PDF and pasted text into case `B2/lease ?#% 77` (Documents page), plus three cases with HTML / `javascript:` payload ids and titles | All accepted; case cards link to `/cases/<encodeURIComponent(id)>` |
| Statuses update on Dashboard | Worker stopped: `2` in progress, card `2 pending` (`08`). Worker started: `2 ready` after about 8 s without reload (`09`); no API request in the 7 s after settling (polling stops) |
| Case detail from its card | URL `/cases/B2%2Flease%20%3F%23%25%2077`, heading shows the exact id (`04`) |
| Search inside the case | Answer "The monthly rent is 4,500 dollars [1]" citing the two documents of that case (`05`) |
| Upload a PDF on the Case detail page | "Uploaded..." then `3 documents · 3 ready` after polling |
| Direct routes with hostile ids (`<img onerror>`, `javascript:alert(1)`, `"><svg onload>`, literal `a%2Fb`, literal `..%2F..%2Fsettings`, unknown) | Heading shows the id as text or the not-found state (`06`); no dialog fired, no injected `img`/`svg` in the DOM |
| Second user opens the first user's case URL | Not-found state, no case cards, no foreign text (`07`) |
| Theme | Settings radio and navbar button both switch; `data-theme` and `localStorage["casecompass.theme"]` survive a reload. Arrow keys do not move the radio choice (T-B2-4) |
| Keyboard focus order | Dashboard: logo, nav links, theme, logout, Upload, AI Research, case cards, View all, case links in the table. Case detail: nav, Back, Title, file, Upload, Question, Search case. Settings: nav, Light, Dark. Every stop has a visible outline or focus ring |
| Layout at 390 and 1280 px, light and dark | `scrollWidth == innerWidth` on all three pages (`10-*`) |
| axe-core | 0 violations on Dashboard, Case detail and Settings: light 390, light 1280, dark 1280 |
| Dashboard with both lists failing (requests answered 500) | Error with Retry, but also "No cases yet", "No documents uploaded yet" and count `0` (T-B2-2, `11`) |

## Files

`01` empty dashboard, `02`/`03` dashboard after uploads, `04` case detail, `05` case search,
`06` not-found, `07` other user, `08`/`09` status change seen by polling, `10-<page>-<theme>-<width>`
layouts, `11` T-B2-2.
