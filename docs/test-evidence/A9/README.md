# A9 evidence: CI hardening and observability (CC-100, CC-101, CC-104, CC-127)

Physical run in a real browser (Playwright, pre-installed Chromium), script `playwright_run.js` (7 of 7
checks passed). There is no Docker daemon in this sandbox, so the compose stack was **not** used; the same
processes were started by hand against the code of this branch:

- Postgres 16 + pgvector, fresh database migrated with `alembic upgrade head` (0007),
- a real RabbitMQ 3.x broker (Debian package) on port 5679,
- the API: `uvicorn app.main:app --workers 2 --proxy-headers --no-access-log`, `LOG_FORMAT=json`,
- the ingest worker (`python -m app.workers.ingest_worker`, real embedder and re-ranker),
- `ci/fake_llm.py` as the LLM (the answer text is a fixed string; retrieval and the passages are real),
- the real `frontend/nginx.conf` (only listen port, root, include path and upstream address changed) serving the
  built React app and proxying `/api/` to the API.

| File | What it shows |
|---|---|
| `01-register.jpg`, `02-dashboard.jpg` | Register through the form, lands on the dashboard |
| `03-paste-form.jpg`, `04-pdf-form.jpg` | Paste-text form and the PDF upload form (the sample judgment `samples/Meera_Raghavan_v_Coastline_Builders.pdf`) |
| `05-documents-ready.jpg` | Both documents reached `ready`: published to RabbitMQ by the API, consumed and embedded by the worker |
| `06-search-result.jpg` | Search answer and five retrieved passages from the pasted text and the PDF |
| `07-logged-out.jpg`, `08-login-again.jpg` | Logout redirects to login; login again works |
| `headers-and-ready.txt` | `X-Request-ID` echoed (`demo-trace-42`) and generated, `/metrics` through nginx is `404`, `/ready` with `rabbitmq: up` |
| `metrics-sample.txt` | First 40 lines of `/metrics` after the run (route templates, no user data) |
| `api-access-log-sample.jsonl`, `worker-log-sample.jsonl` | JSON log lines: `app.access` with `request_id`; worker lines |

Checks asserted by the script: register lands on the dashboard; both documents reach `ready`; search returns an
answer and a retrieved passage; login works again; every `/api/` response the browser saw carried an
`X-Request-ID` (23 distinct ids); `/metrics` through nginx is `404`. A grep of the saved logs, metrics and
headers for the password, the JWT secret and the search question found nothing.

Not covered: the compose stack and its healthcheck (`docker compose up` was not run); the worker heartbeat was
checked by starting the worker and running `python -m app.workers.heartbeat --max-age 90` (exit 0), not by
making the loop hang; the `/metrics` endpoint served by the dev compose port 8000 has no authentication
(direct `curl` to the API port returned the metrics).
