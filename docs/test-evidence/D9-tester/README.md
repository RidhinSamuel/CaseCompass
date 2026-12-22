# D9 tester: production compose over HTTPS (CC-103, CC-101)

Tester run on 2026-12-22 against `origin/main-9v676o` (head 773f998, after the D9 merge). A real Docker daemon was started by hand (`dockerd --iptables=false --storage-driver=vfs`, stopped again by pid afterwards). The images were the developer's local builds (same limits as in `../D9/README.md`: the Dockerfiles could not be built unmodified in the sandbox because of ghcr.io and Alpine mirrors). Stack: `docker-compose.prod.yml` plus `docker-compose.prod-ci.yml`, self-signed certificate for `localhost`, throwaway random secrets kept outside the repository. Raw results: `run-log.txt`. Unit tests: `backend/tests/unit/test_d9_tester.py` (11 strict xfail, ruff clean; the developer's `test_prod_compose.py` still gives 21 passed).

## Verdict

The TLS configuration itself is solid (protocols, ciphers, headers, redirect, cookies, CSRF, limits, exposure, secrets). The weaknesses are operational: a redeploy leaves nginx pointing at a dead address (High), the worker does not survive a host restart, and the bootstrap script can destroy a real certificate. Defects T-D9-1 to T-D9-10 are in `docs/REQUIREMENTS.md`.

## What was checked, result

| Area | Result |
|---|---|
| `${VAR:?}` | JWT, Postgres, RabbitMQ, DOMAIN: each missing or empty value refuses `config`; a weak JWT passes compose and is refused by the API in production |
| TLS | 1.0 and 1.1 refused, 1.2 and 1.3 work, weak ciphers refused, h2 via ALPN, no session tickets on 1.2, no OCSP stapling (not configured), `ci/prod_tls_check.sh` OK |
| Host and forwarded headers | forged `X-Forwarded-Proto` changes nothing (HSTS from `$scheme`); redirect on 80 ignores `Host` and keeps the raw path (no CRLF injection); `X-Forwarded-For` / `X-Real-IP` spoofing does not evade the login or register limits (limits overlay); forged `Host` is served and reflected in API redirects (T-D9-5) |
| Cookies, CSRF | `cc_access` and `cc_refresh`: HttpOnly, Secure, SameSite=lax; JS sees no cookie; state-changing calls with a foreign, `http://`, `null` or no Origin: 403; CORS preflight only for `https://<DOMAIN>` |
| Sizes, smuggling | 11 MB body 413; 9 kB header ok, 70 kB refused; CL+TE, duplicate CL, bad TE: 400/501, nothing pipelined |
| Security headers | CSP, HSTS, nosniff, DENY also on 404, 405, 413 and 502 |
| ACME path | traversal variants never leave the webroot; read-only in nginx; absolute symlink followed (T-D9-10 c) |
| Secrets | none in container logs (also during DB and broker outages), image history, saved image, `.env` files; `docker compose config` prints them (T-D9-10 a) |
| Exposure | host listens on 80 and 443 only; other containers can reach Redis without password and both `/metrics` (T-D9-10 b) |
| Restart | nginx and API killed with `kill -9`: back in under 20 s; after a daemon restart the worker stays down (T-D9-2) |
| Certificate replacement | reload picks up a new certificate; a broken one is refused and the old one stays; failure is invisible (T-D9-9) |
| certbot loop | simulated with a fake certbot: runs repeatedly, survives a failing run, ends on SIGTERM at once |
| `tls_bootstrap.sh` | call order is right; re-run deletes an existing real certificate (T-D9-3) |
| Redeploy | `/api` 502 until nginx reload (T-D9-1) |
| Fixed address | collides with a worker at `--scale worker=6` (T-D9-4) |
| `.gitignore` | only `certs/` is ignored (T-D9-8) |
| README claims | every command and path in "Production with HTTPS" exists and works as written (`make_dev_cert.sh`, `prod.env.example`, `ci/prod_tls_check.sh`, `ci/api_smoke.sh` with `READY_URL`, `--profile letsencrypt` syntax, `certbot/certbot:v3.0.1` image); the claims "AEAD ECDHE only", "HSTS never on port 80", "10 MB limit", "nginx reloads every 12 h" (process seen as PID 27) are true; "certbot checks twice a day" is the 12 h loop |

## Browser click-through (Chromium over `https://localhost`, `playwright_click.js`, no trace)

Steps: open `http://localhost/documents` (lands on the HTTPS login page), register, check cookies (`Secure`, `httpOnly`, `SameSite=Lax`; `document.cookie` empty), log out, log in through the form, paste a text whose title is `<img src=x onerror=alert(1)>` (shown as text, no dialog), wait for `ready`, upload the sample PDF (5 chunks, `ready`), search (answer from the fake LLM with citations), reload (session kept), log out, browser Back (stays on login). No request left HTTPS; the only console errors were the expected `401` of the signed-out session probes.

| File | Shows |
|---|---|
| `01-http-entry-lands-on-https-login.jpg` | plain-HTTP entry ended on the HTTPS login page |
| `02-registered-dashboard.jpg` | dashboard after registering |
| `03-logged-in-again.jpg` | after logging out and in through the form |
| `04-pasted-text-ready.jpg` | pasted text with the markup title, badge `ready` |
| `05-pdf-selected.jpg` | PDF chosen in the upload form |
| `06-after-pdf-upload.jpg` | both documents `ready` |
| `07-search-answer.jpg` | search answer with citations |
| `08-after-logout-back.jpg` | after logout and Back: login page |

## Not verified

- A real Let's Encrypt issuance and renewal (no public domain, no ACME server); the certbot loop and the bootstrap script were run only with stand-ins.
- Unmodified `docker compose build` of the repository's Dockerfiles (ghcr.io blocked here).
- `HTTPS_PORT` other than 443 (T-D9-7 comes from reading and from `config` output, not from a second stack).
- Remote reachability of the bridge addresses (needs iptables, which the sandbox daemon runs without).
- OCSP, HTTP/2 rapid-reset style floods and load behaviour.
