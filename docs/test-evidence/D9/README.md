# D9: production compose over HTTPS (CC-103) and a real Docker run (CC-044, CC-100, CC-101)

Run on 2026-12-22 in the sandbox with a real Docker daemon (`dockerd --iptables=false --storage-driver=vfs`, Docker 29.9.3, started by hand and stopped by pid afterwards).

## What was run

`docker-compose.prod.yml` + `docker-compose.prod-ci.yml` (fake LLM, no API key; throwaway random secrets in a file outside the repo), self-signed certificate for `localhost` from `scripts/make_dev_cert.sh`, nginx on ports 80 and 443. Seven containers ran and reported `healthy` (postgres, redis, rabbitmq, backend, worker, fake-llm, frontend/nginx) after the one-shot `migrate` service exited 0. `run-log.txt` has the output of:

1. `ci/prod_tls_check.sh`: `PROD TLS CHECKS OK` (HTTP/2 200 over TLS with HSTS and the CSP headers; plain HTTP answers 301 to `https://localhost/...` and ignores a forged `Host`; ACME path 404 without a challenge file; TLS 1.2 and 1.3 accepted, 1.1 refused; `/metrics` and `/api/metrics` 404; ports 8000, 5432, 6379, 5672, 15672, 9101 not answering on the host; both `cc_access` and `cc_refresh` cookies `Secure` and `HttpOnly`).
2. `ci/api_smoke.sh` over HTTPS: `SMOKE OK` (register, log in, paste text, ingest to `ready`, upload a PDF, broken PDF is 422, search with hits, second search is a cache hit, log out).
3. Playwright (Chromium 1243 from the sandbox, `e2e/tests/tls.spec.ts`, 1 test passed): clicked through register, dashboard, paste text, wait for `ready`, search, log out, over `https://localhost` with the self-signed certificate (`ignoreHTTPSErrors`). The test also asserts HSTS on the first response, `Secure` and `httpOnly` on both auth cookies, and 404 on `/metrics`.

## Screenshots

| File | What it shows |
|---|---|
| `01-register-https.jpg` | Registration form served over HTTPS |
| `02-dashboard.jpg` | Dashboard after registering (cookies set, `Secure`) |
| `03-document-ready.jpg` | Pasted judgment ingested, badge `ready` |
| `04-search-result.jpg` | Search answer (fake LLM) with citations |
| `05-logged-out.jpg` | After log out a protected page redirects to the login form |

## Real Docker run: what worked and what did not

- The daemon started. Docker Hub pulls worked (`pgvector/pgvector:pg16`, `redis:7-alpine`, `rabbitmq:3.13-alpine`, `python:3.11-slim`, `nginx:1.27-alpine`, `node:20-alpine`).
- **`docker compose build` of the repository's Dockerfiles could not run as written.** `backend/Dockerfile` copies `uv` from `ghcr.io/astral-sh/uv:0.5.11`; the sandbox proxy refused the blob host (`pkg-containers.githubusercontent.com`, HTTP 403). Also, with `--iptables=false` containers have no outside network, so `RUN` steps cannot reach package servers by themselves, and `dl-cdn.alpinelinux.org` is refused (the frontend's `apk upgrade` failed here).
- Workaround used only for this local run (nothing of it is committed): the images were built from scratch copies of the two Dockerfiles in a scratch directory, with `--network host`, the sandbox proxy and CA bundle passed in, `uv` installed with `pip install uv==0.5.11` instead of the ghcr copy, and the `apk upgrade` allowed to fail. Everything else (dependencies from `uv.lock`, the embedding and re-ranker models, `npm ci`, `npm run build`, the nginx config) is the repository's own. So the images in this run are the repository's code but not byte-identical builds of its Dockerfiles; the CI job builds them unmodified.
- `scripts/e2e.sh` / `scripts/e2e.py` is Docker-free by design (it starts its own uvicorn, worker and stub LLM against Postgres, Redis and RabbitMQ). It was run against the sandbox's own Postgres, Redis and RabbitMQ (ports 5432, 6379, 5672 were already in use, so Docker containers could not take them): `E2E OK`, all steps including the kill-the-worker recovery. It was not run against the compose stack; the compose-level equivalent here is the smoke script and the Playwright test above.
- The dev compose (`docker-compose.yml`) was not started here (the host ports it publishes overlap services already running); it is unchanged and still covered by the existing CI jobs.
- Not verified anywhere: a real Let's Encrypt issuance and renewal (`scripts/tls_bootstrap.sh`, the `certbot` service). The compose file validates (`config -q`) and the self-signed path ran; the ACME path has no public domain to test with.

## Fix run (defects T-D9-1 to T-D9-10 from the tester)

Same approach as above (local Docker daemon, locally built images, self-signed certificate, fake LLM), after the fixes. `fix-run-log.txt` has the raw output; `run-log.txt` is the first run.

- T-D9-1: `backend` was stopped and its address taken by another container, so it started with a new address (`.133` -> `.135`); `/api/system/info` through nginx polled once a second: `502` for 14 s while the API started, then `401` (API answering) with **no nginx reload**.
- T-D9-2: `dockerd` stopped and started; backend, worker, frontend, postgres, redis and rabbitmq came back `Up (healthy)`. (The CI overlay's `fake-llm` has no restart policy and stayed down; it is a test helper.)
- T-D9-4: `up -d --scale worker=6`: no error, workers got `.133` to `.139`, nginx kept `.10`.
- T-D9-5: forged `Host: evil.example` answered `421`; a request by IP (no SNI) fails the TLS handshake.
- T-D9-7: a second nginx with `PUBLIC_HTTPS_PORT=8443` answered `308` with `Location: https://localhost:8443/x`.
- T-D9-9: `scripts/cert_expiry_check.py` run in the certbot image against the stack: `valid for 30.0 more days`, exit 0 with a 14-day threshold and exit 1 with a 40-day threshold.
- T-D9-10: redis answers `NOAUTH` without the password; the HTTP redirect is `308`; `ci/prod_tls_check.sh` printed `PROD TLS CHECKS OK` again (now also checks `421` and the by-IP refusal), `ci/api_smoke.sh` `SMOKE OK`, Playwright passed (the screenshots in this folder were retaken).
- Not run for real: T-D9-3 (the bootstrap script is tested with a stub `docker`: an existing real certificate is kept, a failed certbot restores the placeholder, success removes it), `set_real_ip_from` (nginx accepts the config; no proxy in front to test with), the certbot healthcheck's schedule (the script was run by hand).
