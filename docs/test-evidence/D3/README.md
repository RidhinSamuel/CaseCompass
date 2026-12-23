# D3 evidence: the built app behind the real nginx config (CSP, HSTS) (CC-053 criterion 4)

Physical run in a real browser (Playwright, pre-installed Chromium, trace off), script `playwright_run.js`
(`ingest_pending.py` runs the worker function once, as no RabbitMQ was running; `lease.pdf` is the uploaded PDF).
Stack: `npm run build` output served by nginx 1.24 using the repository's `frontend/nginx.conf` and
`frontend/security-headers.conf` (only the root path, the include path, the port 8081 and the upstream address
`127.0.0.1:8000` were changed by `sed`), FastAPI (uvicorn) on a fresh Postgres 16 + pgvector database migrated
to head, and `ci/fake_llm.py` as the LLM (the answer text is a fixed sentence; retrieval and hits are real).
The page's own `document` listener for `securitypolicyviolation` and the browser console were both watched.
Screenshots are JPEG, 1280 px wide. Re-run after the T-D3-3 and T-D3-5 header changes (nginx hides the API's own security headers on `/api/`, relative redirects): same 8 of 8 checks, zero violations.

| File | What it shows |
|---|---|
| `01-login.jpg` | Login page served with the CSP header |
| `02-dashboard-after-register.jpg` | After registering a new user through the form |
| `03-paste-queued.jpg` | Pasted text queued on Documents |
| `04-pdf-queued.jpg` | PDF (`lease.pdf`) queued |
| `05-documents-ready.jpg` | Both documents `ready` after the worker ran |
| `06-search-result.jpg` | Search answer and two cited passages |
| `07-login-again.jpg` | Log out, log in again, Dashboard |

Checks asserted by the script (8 of 8 passed): the document response has
`Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com;
font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; object-src 'none';
base-uri 'self'; form-action 'self'; frame-ancestors 'none'`; no `Strict-Transport-Security` over plain HTTP; both
documents reach `ready`; search shows a cited passage; **zero `securitypolicyviolation` events and zero CSP
errors in the console during register, paste, PDF upload, search, logout and login**; control: an injected inline
`<script>` and an image from `https://example.com` were blocked (`script-src-elem`, `img-src`), so the policy is
really enforced.

What the policy allows beyond `'self'`, and why: `style-src https://fonts.googleapis.com` and
`font-src https://fonts.gstatic.com` because `frontend/index.html` loads the Inter and Outfit fonts from Google
Fonts; `img-src data:` for inline SVG/data images. No `'unsafe-inline'` is needed: the inline `style=` attributes in
the React components are set through the DOM (CSSOM), which a CSP does not block (verified, zero violations).

Not covered: the sandbox proxy blocks `fonts.googleapis.com`, so the fonts themselves were not fetched in this run
(the screenshots use the fallback font); with network access the same two hosts are the ones the policy allows.
HSTS over `X-Forwarded-Proto: https` was checked with `curl` (see `ci/nginx_test.sh`, run locally against this
nginx), not in the browser, because the browser run is plain HTTP. The Docker image itself was not built here
(no Docker daemon); the CI `docker-images` job runs `ci/nginx_test.sh` against it.
