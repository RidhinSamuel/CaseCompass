# D3 tester evidence: the built app behind the repo's real nginx config (CC-053 criterion 4, CC-077, CC-082)

Independent run by the D3 tester, 2026-12-22. Script: `playwright_run.js` (Playwright, Chromium 1243, `--no-sandbox`, trace off),
`ingest_pending.py` (runs the worker function once for pending documents; no RabbitMQ was running, the upload endpoint still
queues the document), `lease.pdf` (the uploaded PDF).

Stack: `npm run build` output served by nginx 1.24 with the repository's `frontend/nginx.conf` and `frontend/security-headers.conf`
(only the root, the include path, the port 8094 and the upstream `127.0.0.1:8093` were changed with `sed`), the FastAPI app (uvicorn) on
a fresh Postgres 16 + pgvector database migrated to head, `ci/fake_llm.py` as the LLM (fixed answer sentence; retrieval and passages
are real). Because the sandbox cannot reach Google Fonts, the two font hosts were answered by Playwright route stubs (a CSS file with an
`@font-face` pointing at `fonts.gstatic.com`, and an 8-byte font file), so the browser did request both hosts and the CSP had to allow them.

Clicked: login page, register through the form, dashboard, Documents (paste text, upload PDF), wait until both are `ready`, Search
(question, answer and cited passages), case detail, Settings, switch to the Dark theme with the Settings radio, dashboard, documents,
case detail, settings and a second search again in dark, log out, protected route redirects to Login, sign in again, unknown route.

| File | What it shows |
|---|---|
| `01-login-light.jpg` | Login page (light), served with the CSP header |
| `02-register-light.jpg` | Register page |
| `03-dashboard-light.jpg` | Dashboard after registering through the form |
| `04-paste-queued.jpg` | Pasted text queued on Documents |
| `05-pdf-queued.jpg` | PDF (`lease.pdf`) queued |
| `06-documents-ready-light.jpg` | Both documents `ready` (worker function run once, no broker) |
| `07-search-answer-light.jpg` | Search: answer and two cited passages (light) |
| `08-case-detail-light.jpg` | Case detail `D3T-CASE` (light) |
| `09-settings-light.jpg` | Settings (light) |
| `10-dashboard-dark.jpg` | Dashboard (dark) |
| `11-documents-dark.jpg` | Documents (dark) |
| `12-case-detail-dark.jpg` | Case detail (dark) |
| `13-settings-dark.jpg` | Settings (dark) |
| `14-search-answer-dark.jpg` | Search answer and passages (dark) |
| `15-login-dark-after-logout.jpg` | After logout, `/documents` redirected to Login (dark) |
| `16-unknown-route.jpg` | Unknown route (SPA fallback) |

Result: 10 of 10 checks passed. The document response carries the CSP and no HSTS over plain HTTP; both documents became `ready`;
the answer and cited passages rendered; **0 `securitypolicyviolation` events and 0 CSP console messages on all pages, both themes**; the
font stub requests to `fonts.googleapis.com` and `fonts.gstatic.com` were made (the decode warning in the console is the 8-byte stub, not a
CSP block); 0 failed requests; the only console errors are 6 `401` responses from the signed-out `/me` and refresh probes; control: an
injected inline `<script>` is blocked.

Not verified here: the real Google Fonts files (stubs only), the Docker image and `ci/nginx_test.sh` inside Docker (no daemon; the same
header checks were run with `curl` against nginx 1.24, see `docs/REQUIREMENTS.md` T-D3-3 to T-D3-5), the GitHub Actions run and the
uploaded coverage artifact, a TLS-terminating proxy in front.
