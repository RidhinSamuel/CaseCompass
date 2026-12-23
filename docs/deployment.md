# Deployment and operations

Section 12 of the former single-file README (getting started, observability, Neon, offline LLM, production HTTPS, TLS behind a proxy; "Running the tests" moved to [testing and CI](testing-and-ci.md)).

## 12. Getting started

### Option A — Docker (whole stack)

Requirements: Docker with Compose v2.

```bash
git clone https://github.com/RidhinSamuel/CaseCompass.git
cd CaseCompass
cp .env.example backend/.env      # then set GEMINI_API_KEY (https://aistudio.google.com/apikey) and JWT_SECRET_KEY (the example has APP_ENV=production, which refuses to start without a strong secret)
docker compose up --build         # no manual migration step: the one-shot `migrate` service runs `alembic upgrade head` first
```

| Service | URL |
|---|---|
| Web app | http://localhost:5173 |
| API + Swagger docs | http://localhost:8000/docs |
| RabbitMQ management | http://localhost:15672 (guest / guest) |

Compose runs Postgres (pgvector), a one-shot `migrate` service (applies the Alembic migrations, then exits; the API and the worker start only after it succeeds), RabbitMQ, the API, one ingest worker and the nginx-served frontend. Redis also starts (query cache and shared rate-limit counters, `maxmemory 128mb` with `allkeys-lru`, no persistence, not published to the host) but nothing depends on it: the API works without it and the worker does not use it, see the [Redis section](architecture.md#redis-optional-query-cache-and-shared-rate-limits). **This compose file is for local development and CI only.** The published ports (5432, 5672, 15672, 8000), the `postgres`/`guest` credentials and the JWT secret in it are marked `DEV ONLY` and must not be exposed publicly; for a production deployment with TLS use `docker-compose.prod.yml` (section "Production with HTTPS" below), or the Neon path below. The backend image build retries the embedding and re-ranker model downloads (5 attempts, growing pause) so a transient Hugging Face failure does not fail the build; the image contents are unchanged. Memory limits are set per the guidance below: API 2 GB, worker 1 GB, frontend 128 MB (these are limits chosen from the ~580 MB-per-process figure, not measured under load). RabbitMQ is "healthy" only when its AMQP listener accepts connections, and the API and worker wait for that (`depends_on: service_healthy`); the worker also retries the broker connection itself and restarts on failure (see [Ingestion reliability](architecture.md#ingestion-reliability)). The worker's healthcheck reads a heartbeat file that the worker's event loop touches every 15 seconds (`app/workers/heartbeat.py`; unhealthy when it is older than 90 s), so a hung loop or consumer is detected; a long embedding job runs in a thread and does not stop the heartbeat, and a broker outage is not detected by it (the connection reconnects by itself and the worker logs it). Container logs are rotated by Docker (`json-file`, 3 files of 10 MB per container). Values in `docker-compose.yml`'s `environment:` override `backend/.env` (so local Docker runs in development mode). Scale workers with `docker compose up --scale worker=3` (remove the worker's `container_name` first).

### Observability

- **Request id.** Every API response carries `X-Request-ID`. A client-supplied value is kept when it is, as a whole (`fullmatch`, so a trailing newline is refused), 1 to 64 characters of `[A-Za-z0-9._-]`, otherwise a UUID4 hex is generated (an unsafe value is never echoed or logged). The id is in every log line written while the request runs (`[id]` in the text format, `request_id` in JSON) and on error responses, including the `500` page.
- **Access log.** One `app.access` line per request: method, path **without the query string**, status and duration in ms. Control characters in the logged path (a percent-decoded `%0a` is a real newline) are escaped (`\n`, `\x1b`), and the text formatter escapes them in every message, so a client cannot forge a second log line; a traceback keeps its lines. Request and response bodies are never logged, so search questions and document text cannot reach the logs (a test searches a unique string and greps the captured logs). The Dockerfile starts uvicorn with `--no-access-log` because its own access log prints the query string and has no request id.
- **Secrets in logs.** A filter masks bearer/basic tokens, the whole value of an `Authorization:` header (any scheme, e.g. `Token`), `password=`, `token=`, `api_key=` style values (also quoted, `password="..."`, `password='...'`, and in a Python dict repr `{'password': '...'}`; JSON fields, cookie tokens and `GEMINI_API_KEY=...`), a `?key=` / `&key=` query parameter (Gemini) and the password in connection URLs (also with an empty user, `redis://:pw@host`), the whole value of any `Cookie:` or `Set-Cookie:` header (the app's own `cc_access` and `cc_refresh`, or any other cookie name), URL-encoded `name%3Dvalue` pairs, the app's `cc_access` / `cc_refresh` as `key=value`, `private_key=`, a `Digest` Authorization value (to the end of the line and over indented continuation lines) and tuple reprs such as `('password', '...')`, in the message and in tracebacks. It is pattern based: a secret in a free-text sentence with no such key name is not recognised, and a quoted value is masked up to its closing quote (a quote inside the secret ends the mask early).
- **`GET /metrics`** (Prometheus text format, `casecompass_http_requests_total{method,route,status}`, `casecompass_http_request_duration_seconds` histogram, `casecompass_queue_published_total`, plus `casecompass_rerank_duration_seconds` (histogram) and `casecompass_rerank_failures_total`, `casecompass_llm_request_duration_seconds` (histogram) and `casecompass_llm_errors_total{kind}` for the API process). The `route` label is the route template (`/api/documents/{document_id}`), and URLs that match no route are all `unmatched`, so ids and scanner paths cannot create series; there are at most 500 series per process, then an `overflow` label. No label holds a user, email, case, document id or query text. The counters are in memory per uvicorn process (`WEB_CONCURRENCY` processes, a scrape hits one of them) and reset on restart. **Exposure:** the shipped nginx only proxies `/api/` and answers `/metrics` with an explicit `404` (checked in `ci/nginx_test.sh`), but the dev compose file publishes the API on port 8000 (DEV ONLY), which serves `/metrics` without authentication; in any real deployment keep the API port on the internal network and scrape it from there, or set `METRICS_ENABLED=false`.
- **Worker metrics (CC-104).** The worker is a separate process, so its counters are not on the API's `/metrics` (that endpoint only sees its own process). With `WORKER_METRICS_PORT` above 0 the worker starts a small stdlib HTTP server (`app/workers/metrics_server.py`, a daemon thread) that answers `GET /metrics` with the worker's own registry and `404` for any other path: `casecompass_ingest_jobs_total{outcome=ingested|skipped|not_found|failed|retry}`, `casecompass_ingest_failures_total`, `casecompass_ingest_job_duration_seconds` (histogram), and the re-rank series (the worker does not re-rank, so those stay 0 there). In compose it listens on `worker:9101` inside the compose network and the port is not published (a test checks the worker service has no `ports:`); read it with `docker compose exec worker python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:9101/metrics').read().decode())"` or scrape it from another container. Each endpoint also renders the other process's metric families, always at 0 (the API's `/metrics` shows `casecompass_ingest_failures_total 0` however many documents the worker failed), so a 0 on the API endpoint does not mean "no failures": read ingest series from the worker endpoint and HTTP, re-rank and LLM series from the API. The worker's metrics handler has a 10 s socket timeout. Same rules as the API: no per-user, document or query label (outcome and error kind come from closed sets, anything else is counted as `other`), in memory, reset on restart, unauthenticated. nginx still answers `/metrics` with `404`, and the worker port is not behind nginx at all.
- **Worker logs.** Every line written while a job runs carries ` job=<document id>` in the text format and `job_id` in JSON (a context variable set in `process_document`; the job id is the document id, there is no separate id). The heartbeat timer thread runs in a copy of the job's context, so its lines carry the id too; the sweeper is outside any job and carries none. A busy or invalid metrics port is logged as a warning and the worker runs without metrics (it never stops ingestion). The request id is `-` (the upload request's id is not put in the queue message), and with `LOG_FORMAT=json` uvicorn's own start-up lines stay plain text. Logs `Ingested document <id>: N chunks (attempt n)` and failures with the document id, and the sweeper logs its counts; it uses the same `LOG_LEVEL` and `LOG_FORMAT`. Its metrics are described above.

### Option B — local development

Requirements: Python 3.11+ (CI runs the backend unit and smoke tests on 3.11 and 3.13; 3.12 is not tested), [`uv`](https://github.com/astral-sh/uv), Node.js 20+, and Postgres 16 with pgvector + RabbitMQ (easiest: `docker compose up postgres rabbitmq`). Redis is optional: leave `REDIS_URL` empty, or run one yourself (for example `docker run -p 6379:6379 redis:7-alpine`) and set `REDIS_URL=redis://localhost:6379/0`.

```bash
# Backend API
cd backend
uv sync --extra dev
export GEMINI_API_KEY=...            # or put it in backend/.env
uv run alembic upgrade head
uv run uvicorn app.main:app --reload # http://localhost:8000

# Ingest worker (second terminal)
cd backend && uv run python -m app.workers.ingest_worker

# Frontend (third terminal)
cd frontend
npm install
npm run dev                          # http://localhost:5173, proxies /api to :8000
```

### Deploying with Neon (database) and a container host

Neon is managed Postgres with the **pgvector** extension, so it holds everything: users, documents and chunk vectors, in one database. Nothing else needs a separate vector database.

1. **Neon:** create a project. Copy both connection strings: the **pooled** one (host contains `-pooler`) for the app, and the **direct** one for migrations. A `postgresql://…` URL is accepted as-is; the app switches it to the psycopg driver.
2. **Create the tables** once, and again after each schema change, using the direct URL:
   ```bash
   cd backend
   DATABASE_URL='postgresql://…direct…/neondb?sslmode=require' uv run alembic upgrade head
   ```
3. **API service:** build `backend/Dockerfile`. Set `APP_ENV=production`, `DATABASE_URL` (pooled), `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `RABBITMQ_URL` and `CORS_ORIGINS` (your frontend URL). Health check: `/ready`.
4. **Worker service:** same image, start command `python -m app.workers.ingest_worker`, same variables.
5. **Frontend:** e.g. Vercel, building `frontend/` with `VITE_API_BASE_URL=https://<your-api-host>/api`.

Memory (`docker-compose.yml` uses the same numbers): each API or worker process uses about **580 MB** with the embedding model loaded. Give the worker 1 GB, and the API 1 GB with `WEB_CONCURRENCY=1` or 2 GB with the default two processes. **The PDF reader processes count too.** Each API process may run `PDF_EXTRACT_MAX_PARALLEL` readers, each capped at `PDF_EXTRACT_MEMORY_MB` of address space (an upper bound of its memory), so the API container needs at least `WEB_CONCURRENCY x (580 + PDF_EXTRACT_MAX_PARALLEL x PDF_EXTRACT_MEMORY_MB)` MB. The container also runs uvicorn's supervisor process (28 MB measured) and the multiprocessing resource tracker (16 MB), so the budget is `WEB_CONCURRENCY x (580 + PDF_EXTRACT_MAX_PARALLEL x PDF_EXTRACT_MEMORY_MB) + 44`. The defaults give 2 x (580 + 2 x 200) + 44 = **2004 MB**, inside the 2048 MB `mem_limit` of `docker-compose.yml` with **44 MB** to spare (the earlier defaults, 220 MB per reader, gave 2084 MB with the supervisor, above the limit; the first defaults, 1024 MB per reader, gave 5256 MB before the supervisor is added). `backend/tests/unit/test_a3_retest_fixes.py::test_default_pdf_budget_fits_the_backend_container_limit` and `test_a3_retest2.py::test_memory_budget_counts_every_process_in_the_backend_container` read the defaults, the Dockerfile's `WEB_CONCURRENCY` default and the compose `mem_limit` and fail if the sum no longer fits; the readers' `oom_score_adj` of 1000 makes the kernel kill a reader first. With the 200 MB cap the 610,929-byte hostile file (inflates to 200 MB) is still read (`201`, 9.5 s) and so is a 300-page PDF with an image on every page (0.6 s); these were not measured in a real 2 GB container (the backend image cannot be built in the test environment). A reader needs about 103 MB of address space before it opens a PDF (measured), so values below about 110 MB make every upload fail with `422`; when you raise the memory, raise the container limit by `WEB_CONCURRENCY x PDF_EXTRACT_MAX_PARALLEL x` the increase.

### Run fully offline with an open-source LLM

The answer step only needs an **OpenAI-compatible** chat endpoint, so no code change is needed to swap Gemini for a local model. The screenshots and video were made this way, on a 4-core CPU with no GPU:

```bash
# 1. Serve a small open model (Qwen2.5-3B-Instruct, ~2 GB, 4-bit GGUF) with llama.cpp
python -m venv llm && . llm/bin/activate
pip install "llama-cpp-python[server]" huggingface_hub
python -c "from huggingface_hub import hf_hub_download as d; d('Qwen/Qwen2.5-3B-Instruct-GGUF','qwen2.5-3b-instruct-q4_k_m.gguf',local_dir='models')"
python -m llama_cpp.server --model models/qwen2.5-3b-instruct-q4_k_m.gguf \
  --model_alias qwen2.5-3b-instruct --n_ctx 4096 --port 8081

# 2. Point the backend and worker at it
export GEMINI_BASE_URL=http://127.0.0.1:8081/v1
export GEMINI_MODEL=qwen2.5-3b-instruct
export GEMINI_API_KEY=local          # any non-empty value
```

The embedding model (MiniLM) already runs locally. On that CPU, ingesting the sample judgment takes a few seconds and an answer takes about 15–30 seconds. Any other OpenAI-compatible server works the same way, e.g. Ollama at `http://localhost:11434/v1` or vLLM.

### Production with HTTPS (`docker-compose.prod.yml`, CC-103)

One compose file that runs the whole stack with TLS terminated by the **same nginx** the dev stack uses (decision P15: Option 1 was first drawn with Caddy and was changed to nginx plus certbot after the owner asked whether the existing nginx could do it: one proxy, and the existing config and security headers stay). The dev `docker-compose.yml` and `frontend/nginx.conf` are unchanged.

What differs from the dev compose:

- Only nginx publishes ports: **80** (redirects everything with `308` to `https://$DOMAIN` (plus `:HTTPS_PORT` when it is not 443) and serves the ACME http-01 path `/.well-known/acme-challenge/`) and **443** (TLS 1.2 and 1.3, AEAD ECDHE ciphers only, HTTP/2). Postgres, Redis, RabbitMQ (no management UI), the API (`:8000`, so its unauthenticated `/metrics` too) and the worker metrics port are on the compose network only. nginx answers `/metrics` and `/api/metrics` with 404. Redis has a password (`REDIS_PASSWORD`, in `REDIS_URL`); the API and worker `/metrics` are still open to other containers on the compose network (no auth; they hold no user data), which is why nothing else may be attached to that network.
- `APP_ENV=production`, `DEBUG=false`, `LOG_FORMAT=json`; `CORS_ORIGINS` is `["https://$DOMAIN"]`; `FORWARDED_ALLOW_IPS` is nginx's fixed address, so the API sees the scheme `https` and sets `Secure` cookies.
- Secrets come from the environment (`--env-file .env.prod`, template `prod.env.example`). `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `REDIS_PASSWORD` and `DOMAIN` are required (`${VAR:?}`): compose refuses to start without them; no default `guest` or `postgres` credentials. **The three passwords go into connection URLs unencoded, so they must be URL-safe** (`openssl rand -hex 24`); `@ / : # ? %` break the URL. `docker compose config` prints the secrets in clear text: do not paste its output (CI uses `config -q`).
- HSTS (`max-age=31536000; includeSubDomains`) is sent when nginx itself served the request over TLS (`map $scheme $hsts_value` in `frontend/nginx.tls.conf.template`); it is never sent on port 80. The template is mounted into the stock nginx image (`/etc/nginx/templates`, `envsubst` fills in `DOMAIN`) and keeps the `/api` proxy (the backend address is re-resolved through Docker's DNS every 10 s, so recreating the API container with `up -d --build` needs no nginx reload; a forged `Host` is answered `421` or refused, and `Host` sent to the API is pinned to `DOMAIN`), `X-Forwarded-For` replacement, security headers, 10 MB body limit and `/healthz` of `nginx.conf`.

All services restart with `unless-stopped` (also after a Docker daemon or host restart; the one-shot `migrate` does not). nginx's fixed address is outside the network's `ip_range`, so scaled workers cannot take it. To put another trusted load balancer in front of nginx set `TRUSTED_PROXY_CIDR` (default off). Git ignores `*.pem`, `*.key`, `privkey*`, `fullchain*` and `certs/`; CI fails if a key or certificate file is tracked.

Two ways to get a certificate (both write `certs/live/<DOMAIN>/fullchain.pem` and `privkey.pem`; `certs/` is git-ignored and mounted into nginx read-only):

```bash
# (a) Real domain, Let's Encrypt via the certbot service (webroot mode). DNS for DOMAIN must point
#     here and ports 80 and 443 must be reachable from the internet.
cp prod.env.example .env.prod           # set DOMAIN, ACME_EMAIL, JWT_SECRET_KEY, POSTGRES_PASSWORD, RABBITMQ_PASSWORD
set -a; . ./.env.prod; set +a
scripts/tls_bootstrap.sh                 # temporary self-signed cert -> nginx up -> certbot certonly -> reload
docker compose --env-file .env.prod -f docker-compose.prod.yml --profile letsencrypt up -d --build
#     the certbot service then runs `certbot renew` every 12 h; nginx reloads every 12 h to pick up a renewed
#     certificate (failures are logged) and the certbot container turns unhealthy when the certificate nginx serves
#     expires within 14 days (`docker compose ps`). `tls_bootstrap.sh` never touches an existing real certificate or any other file in `live/<DOMAIN>/`; on Ctrl-C, SIGTERM or SIGHUP during certbot it puts the placeholder certificate back (T-R3-5, T-R4-3). A signal sent to the script alone is handled after the running certbot command ends; if that command has already written a real certificate, the script keeps it and does not restore the placeholder (T-R4-2).

# (b) Local or CI test, self-signed certificate (browsers will warn; trust certs/live/localhost/fullchain.pem for curl)
scripts/make_dev_cert.sh localhost ./certs
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build        # with DOMAIN=localhost in .env.prod
# add -f docker-compose.prod-ci.yml for the fake LLM (no API key) and lifted rate limits; never for real use
```

Check it: `CERT=certs/live/localhost/fullchain.pem ci/prod_tls_check.sh` (TLS versions, redirect, HSTS, ACME path, `/metrics` hidden, no host-published database/broker/API ports, `Secure` cookies) and `BASE=https://localhost ORIGIN=https://localhost READY_URL=http://<backend container IP>:8000/ready ci/api_smoke.sh`. CI job "Docker • production compose over HTTPS" runs both plus a Playwright click-through (`e2e/tests/tls.spec.ts`) and validates `docker compose -f docker-compose.prod.yml config`. **Not verified:** a real Let's Encrypt issuance and renewal (`scripts/tls_bootstrap.sh` and the certbot service were never run against the live ACME servers; there was no public domain), and the stack has no managed backups, scaling or log shipping. Postgres here is the `postgres_data` volume; the Neon path below stays the alternative.

### TLS and HSTS behind a proxy

The dev/CI nginx (`frontend/nginx.conf`) listens on plain HTTP (port 80) only; when it is used behind a proxy or load balancer, TLS is terminated there. (The production compose above terminates TLS in nginx itself and needs none of this.) That proxy **must set `X-Forwarded-Proto: https`** (and overwrite any value the client sent): nginx sends `Strict-Transport-Security` only when it sees that header, so without it HSTS is never sent. A client that fakes the header over plain HTTP gains nothing: browsers ignore HSTS on insecure transport (RFC 6797 section 8.1). nginx also hides the API's own security headers on `/api/` (`proxy_hide_header`), so the client gets exactly one `Content-Security-Policy`, `Referrer-Policy`, `X-Frame-Options`, `X-Content-Type-Options` and (only behind TLS) `Strict-Transport-Security`; the API's `Cache-Control: no-store` on `/api/auth/*` still passes through. `absolute_redirect off` keeps redirects such as `/assets` to `/assets/` relative, so they never turn into an `http://` URL behind the TLS proxy.

