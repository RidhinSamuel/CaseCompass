# A9 independent tester evidence (CC-100, CC-101, CC-104, CC-024 criterion 4, CC-127 / T-A8-1)

Tester branch `test/A9`, code of `ticket/A9-ci-observability` at 90b0282. **No Docker daemon in this sandbox**, so the compose stack was
not used. What was run, by hand, on this machine: Postgres 16 + pgvector (fresh database, `alembic upgrade head`), a real RabbitMQ 3.x
(Debian package), Redis, `ci/fake_llm.py` as the LLM (answer text fixed; retrieval and passages are real), the API
(`uvicorn app.main:app --workers 2 --proxy-headers --no-access-log`, `LOG_FORMAT=json`), the ingest worker
(`python -m app.workers.ingest_worker`, real embedder and re-ranker), and the real `frontend/nginx.conf` (only listen port, root,
include path and upstream address changed) serving the built React app. Browser: Playwright with the installed Chromium, no trace.
Script: `playwright_run.js` (9 of 9 checks passed). `observed-headers.json` is the raw probe result.

| Screenshot | Clicked / typed | Expected | Actual |
|---|---|---|---|
| `01-register-filled.jpg` | Open `/register`, fill name, email, password | Form filled | As expected |
| `02-dashboard-after-register.jpg` | Click Create account | Dashboard | Dashboard, user name in header |
| `03-login-filled.jpg` | Logout, then fill the login form | Login form | As expected |
| `04-paste-text-form.jpg` | Documents, Paste text, title, case id, text | Form filled | As expected |
| `05-pdf-upload-form.jpg` | Upload PDF, choose `samples/Meera_Raghavan_v_Coastline_Builders.pdf` | Form filled | As expected |
| `06-documents-pending-or-processing.jpg` | Queue Ingestion Job (both) | Documents listed, not yet all ready | Listed |
| `07-documents-ready.jpg` | Wait (RabbitMQ publish, worker consume, embed) | Both `READY` (PDF 5 chunks, paste 1) | Both READY |
| `08-search-result.jpg` | AI Search, "What rate of compensation applies for delay?", Run Search | Answer and passages | Fake-LLM answer and the passages from both documents |
| `09-logged-out-redirected-to-login.jpg` | Logout, open `/documents` | Redirect to login | Login page |
| `10-login-again-dashboard.jpg` | Sign in again | Dashboard | Dashboard |
| `11-observed-headers-table.jpg` | (script renders what Chromium received) | `X-Request-ID` on every `/api` response; own id echoed; bad ids replaced; `/metrics` never served | 28 `/api` responses, 28 distinct ids, 0 missing; `tester-trace-001` echoed; 200-char id and `a b` replaced by 32-hex ids; `/metrics`, `//metrics`, `/api/../metrics`, `/%6detrics`, `/api/metrics`, `/api/%2e%2e/metrics` all 404 |

Leak grep after the run (API log, worker log, nginx access log, `/metrics` body): the test email, its local part prefix, the password,
the JWT secret, the search question, a unique marker from the pasted text, a sentence from the pasted text, the display name,
`Bearer`, cookie names, `eyJ`, the RabbitMQ password: 0 matches in each. Other manual probes (not screenshots): header injection
(CRLF, 200 chars, unicode, space: replaced; raw `\x0b` request rejected 400 by uvicorn), 700 random URLs and 300 random methods gave one
`unmatched` series per method/status (55 lines in `/metrics`), extra paths `/metrics/` and `/METRICS` return the SPA page, `/metrics%00` 400.
Broken things found (not fixed here, see `docs/REQUIREMENTS.md` T-A9-1 to T-A9-5): `/ready` says `rabbitmq: up` with the broker stopped;
log-line forging with `%0a` in the path in text format; `\n` accepted by the request id regex.

Worker heartbeat: file touched every 15 s; the worker process stopped with SIGSTOP: `python -m app.workers.heartbeat --max-age 90` exit 0
at +20 s and exit 1 at +101 s; after SIGCONT exit 0 again. Not run: compose healthcheck wiring, Docker log rotation, the GitHub Actions jobs.
