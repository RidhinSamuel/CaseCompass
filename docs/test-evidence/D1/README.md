# D1 evidence: live Gemini, real browser (CC-042, CC-043, CC-044)

Playwright (pre-installed Chromium, Dec 2026), script `playwright_run.js` (9 of 9 checks passed; re-run after the T-D1-1 UI change and the T-D1-4 answer check), real model
`gemini-3.5-flash-lite` (the app's default). No Docker daemon in this sandbox, so the processes were started by hand:
uvicorn (`app.main:app`), the ingest worker (real local embedder and re-ranker), the Vite dev server on :5173
proxying `/api` to the API, Postgres 16 + pgvector, Redis and a private RabbitMQ node. The Gemini key was a
placeholder string; the sandbox proxy adds the real credential (it was never read, printed or stored).

| File | What was clicked | Result |
|---|---|---|
| `01-register.jpg` | Register form filled (user A) | Lands on the dashboard |
| `02-paste-form.jpg` | Documents > Paste text, short unrelated lease note | Form filled, queued |
| `03-pdf-form.jpg` | Documents > Upload PDF, `samples/Meera_Raghavan_v_Coastline_Builders.pdf` | Form filled, queued |
| `04-documents-ready.jpg` | Wait on the status badges | Both documents `ready` |
| `05-search-answer.jpg` | AI Search: "Did the COVID-19 pandemic excuse the whole delay in handing over possession?" | Answer from the real model: no, only 6 months (25 March to 25 September 2020) was excused, with `[1]` and `[3]` markers; passage 3 is the HELD paragraph. Five passages listed, each labelled "Match n of 5" (the old "Relevance: n%" badge, which showed 0.0% for the HELD passage, is gone: T-D1-1) |
| `06-second-user-not-found.jpg` | Register user B, ask the same question | "I could not find that in your documents." |

Checks asserted by the script: register lands on the dashboard; both documents reach `ready`; the answer is not the
stub text; it has an inline `[n]` marker; it states the 6-month extension; the HELD paragraph is listed among the
retrieved passages; the passages are labelled "Match n of 5" and no percentage or "Relevance" text is shown; user A does not see "I could not find"; user B does.

Related, not in screenshots: `pytest -m live` (12 of 12 passed, including the 10-document injection set) and
`scripts/e2e.sh` (stub LLM, includes the worker-kill recovery step). See `docs/REQUIREMENTS.md` CC-042/043/044.
