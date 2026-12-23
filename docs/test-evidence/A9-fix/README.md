# A9 fix evidence (T-A9-1, T-A9-2, T-A9-3, T-A9-5)

Same hand-started stack as `docs/test-evidence/A9/` (no Docker daemon): Postgres 16 + pgvector, a real RabbitMQ,
2 uvicorn workers, the ingest worker, `ci/fake_llm.py`, and the shipped `frontend/nginx.conf` in front. Default
`LOG_FORMAT=text`. Browser: Playwright with Chromium, script `playwright_run.js` (3 of 3 checks passed).

| File | What it shows |
|---|---|
| `01-register.jpg` | Register form |
| `02-documents-ready.jpg` | Pasted document queued through RabbitMQ and ingested by the worker (`ready`) |
| `03-search-result.jpg` | Search answer and the retrieved passage |
| `server-side-fixes.txt` | T-A9-2: a request through nginx with `%0a` in the path is one access-log line with `\n` shown (`cat -A` shows a single `$`). T-A9-1: `/ready` answers `rabbitmq: up`, then `down` 3, 11 and 19 s after `rabbitmqctl stop_app`, then `up` again 12 s after `start_app` (before the fix it stayed `up`) |

All 12 `/api/` responses the browser saw carried `X-Request-ID`. T-A9-3 (a trailing newline in the id) cannot be
sent over HTTP/1.1, so it is covered by unit tests only. T-A9-5 is a test-suite change.
Not covered: `/ready` was read from the API, whose two processes each keep their own state (both agreed here).
