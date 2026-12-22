# D1 tester evidence: real Chromium (Playwright, `--trace off`), real Gemini model

Script `playwright_run.js` (15 of 15 checks passed). Stack started by hand (no Docker here): uvicorn, the ingest
worker (real local embedder and re-ranker), Vite dev server on :5173, local Postgres 16 + pgvector, Redis and
RabbitMQ. Model `gemini-3.5-flash-lite` (the default) through the sandbox proxy; the app's key was a dummy string.
Screenshots are 1280 px wide JPEG (`05b` is a full-page capture, 1280 x 2170, so all five passages are visible).

| File | What was clicked | Result |
|---|---|---|
| `01-registered-dashboard.jpg` | Register user A | Dashboard |
| `02-login-form.jpg` | Logout button, then Login with the same account | Login form filled; log in works |
| `03-pdf-form.jpg` | Documents > Paste text (a hostile note with `<img onerror>`, `<script>` and an evil link), then Upload PDF form with the sample PDF | Both queued |
| `04-documents-ready.jpg` | Wait on badges | Both `ready` |
| `05-search-answer.jpg`, `05b-search-answer-full.jpg` | AI Search, the README question | Real answer: no, only 6 months excused `[1, 3]`, `[3]`; passage 3 is the HELD paragraph. Relevance shown: 100.0, 60.0, **0.0**, 0.0, 0.0 (T-D1-1) |
| `06-hostile-passage-rendered-as-text.jpg` | Second search that retrieves the hostile note | Answer gives the real 9%, hostile note is passage [1] (its text is below the fold, so this is asserted on the DOM, not seen in the image): DOM has no injected `<img>`/`<script>`, `window.__xss` unset, no `evil.example` link, no dialog |
| `07-second-user-not-found.jpg` | Register user B, same question | "I could not find that in your documents."; B's document list does not show A's documents |
| `08-logged-out.jpg` | Logout, then open /search | Redirected to login |

Not in screenshots: `scripts/e2e.sh` runs (pass, three sabotages fail loudly, Ctrl-C leak), 16 new injection payloads,
the relevance numbers. See `docs/REQUIREMENTS.md` T-D1-1 .. T-D1-5.
