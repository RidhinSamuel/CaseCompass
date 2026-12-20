# B2 evidence: Dashboard, Case detail, Settings, theme

Taken against the real stack parts: FastAPI backend (uvicorn) on a local Postgres 16 + pgvector with
migrations applied, and the Vite dev server proxying `/api`. One demo user was registered and seven
documents seeded in three cases (plus one without a case) with statuses ready, processing, pending, failed.
No ingest worker or RabbitMQ was running, so processing and pending documents stay as they are.
Logged in through the login form with Playwright (Chromium), viewport 1280 px, `colorScheme` set per theme.

| File | Page | Theme |
|---|---|---|
| `dashboard-light.jpg`, `dashboard-dark.jpg` | `/dashboard` | light, dark |
| `case-detail-light.jpg`, `case-detail-dark.jpg` | `/cases/Smith%20v.%20Jones` | light, dark |
| `settings-light.jpg`, `settings-dark.jpg` | `/settings` | light, dark |
| `dashboard-mobile.jpg` | `/dashboard` at 390 px | dark (system default of the context) |

Measured in the same run: `scrollWidth == innerWidth` on all three pages at 1280 px in both themes and at
390 px; clicking Dark on Settings set `data-theme="dark"` and it was still dark after a reload.
Not covered by screenshots: search results on the case page (needs the embedding model downloaded; covered
by a component test with a mocked API) and the upload success path.
