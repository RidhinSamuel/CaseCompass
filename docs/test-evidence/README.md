# Test evidence: browser (web automation) screenshots

Real-browser runs (Playwright with Chromium) against the running app: register, log in, paste text, upload a PDF, search, open cases, switch theme, small screens. Each folder holds the screenshots one tester or developer took and a README that says what was clicked and what happened. Folders are named after the ticket batch. Screenshots are JPEG, at most 1280 px wide.

Reports written before D12 refer to "the README" and its section numbers; that file was split into pages under `docs/` (section 5 and 9 in `docs/architecture.md`, 6 in `docs/ai-ml-pipeline.md`, 10 in `docs/security.md`, 11 in `docs/evaluation.md` and `docs/testing-and-ci.md`, 12 in `docs/deployment.md`, 13 in `docs/configuration.md`, 15 in `docs/known-limitations.md`), numbering kept.

Open each folder's README for the steps and the pass/fail table. The images below are the same files, grouped by folder.


## D14
Batch D14: the logout step of the production-compose browser test (race in the test, fixed with a wait for the logout response) and the end-to-end run against the real Gemini model (`scripts/e2e.sh --live`, plus a Playwright click-through: register, paste text, upload a PDF, search, log out, second user). Chromium on the Vite dev server with the real API and worker.

[Notes](D14/README.md) · [register](D14/01-register.jpg) · [paste form](D14/02-paste-form.jpg) · [PDF form](D14/03-pdf-form.jpg) · [documents ready](D14/04-documents-ready.jpg) · [search answer](D14/05-search-answer.jpg) · [logged out](D14/06-logged-out.jpg) · [second user](D14/07-second-user-not-found.jpg)

## D16
Batch D16 (T-R4-1, T-R4-4). Real Chromium (Playwright) at 320 px on the Vite dev server with the `/api` calls answered by route stubs (rendering only): the paste form with control-character-only text shows the 422 message, and the Search case filter numbers two long ids that differ only in the middle.

[Notes](D16/README.md) · [paste error](D16/T-R4-1-paste-control-chars-error-320.jpg) · [case filter](D16/T-R4-4-search-320-numbered-labels.jpg)

## D13
Batch D13 (T-R3-1..5, 7). T-R3-4 touches the UI: the Search case filter at 320 px with two long case ids that differ only in the middle. Real Chromium (Playwright) on the Vite dev server with the `/api` calls answered by route stubs (rendering only).

[Notes](D13/README.md) · [screenshot](D13/T-R3-4-search-320-middle-differs.jpg)

## D11
Batch D11 (T-U1-1..7, T-R2-1..5). Only T-R2-5 touches the UI: the Search page's case filter at 320 px with two case ids that share their first 40 characters. The check is a real Chromium (Playwright) run against the Vite dev server with the `/api` calls answered by route stubs (no backend), so it shows the rendering only.

[Notes](D11/README.md) · [screenshot](D11/T-R2-5-search-320-two-long-case-ids.jpg)

## A1b

Playwright (pre-installed Chromium) against a local stack on 2026-12-20: API (`uvicorn`), the real ingest worker (local fastembed model, in-worker sweeper every 30 s, `PROCESSING_TIMEOUT_SECONDS=60`), Vite dev server, Postgres 16 + pgvector and a private RabbitMQ node. Four text documents were uploaded through the API and ingested by the worker (`ready`), then changed in the database:

[Full notes and steps](A1b/README.md)

**01-before-sweep.jpg**

![01-before-sweep.jpg](A1b/01-before-sweep.jpg)

**02-failed-reasons.jpg**

![02-failed-reasons.jpg](A1b/02-failed-reasons.jpg)

**03-xss-escaped.jpg**

![03-xss-escaped.jpg](A1b/03-xss-escaped.jpg)

**04-list-error-retry.jpg**

![04-list-error-retry.jpg](A1b/04-list-error-retry.jpg)

**05-after-retry-list.jpg**

![05-after-retry-list.jpg](A1b/05-after-retry-list.jpg)

**06-retry-corrupt-row-500.jpg**

![06-retry-corrupt-row-500.jpg](A1b/06-retry-corrupt-row-500.jpg)


## A1c

Playwright (pre-installed Chromium, no trace) on 2026-12-20 against a local stack: API (`uvicorn`, Python 3.11, the Docker image's version) on Postgres 16 + pgvector, Vite dev server, no broker (the retry's publish fails and is logged; the document stays `pending`). One user with two rows written in the database: a `ready` document and a `failed` row whose `doc_metadata` is `{"x": <arrays nested 1

[Full notes and steps](A1c/README.md)

**01-corrupt-row-before-retry.jpg**

![01-corrupt-row-before-retry.jpg](A1c/01-corrupt-row-before-retry.jpg)

**02-after-retry-pending.jpg**

![02-after-retry-pending.jpg](A1c/02-after-retry-pending.jpg)

**03-after-worker-ready.jpg**

![03-after-worker-ready.jpg](A1c/03-after-worker-ready.jpg)


## A3

Playwright (pre-installed Chromium, no trace) on 2026-12-20 against a local stack: API (`uvicorn`, Python 3.13) on Postgres 16 + pgvector, Vite dev server, no broker (publish fails and is logged; documents stay `pending`). The API was started with `MAX_RAW_TEXT_CHARS=5000` and `MAX_PDF_PAGES=50` so the limits are reachable from the form. The user registered as `a3ui...@Example.com` and logged in w

[Full notes and steps](A3/README.md)

**01-pdf-upload-ok.jpg**

![01-pdf-upload-ok.jpg](A3/01-pdf-upload-ok.jpg)

**02-paste-text-ok.jpg**

![02-paste-text-ok.jpg](A3/02-paste-text-ok.jpg)

**03-raw-text-422.jpg**

![03-raw-text-422.jpg](A3/03-raw-text-422.jpg)

**04-pdf-pages-422.jpg**

![04-pdf-pages-422.jpg](A3/04-pdf-pages-422.jpg)


## A3-retest

Retest on 2026-12-20 of branch `ticket/A3-documents-api` (commit `29ad8bf`), on branch `retest/A3`.

[Full notes and steps](A3-retest/README.md)

**01-limit-message-no-prefix.jpg**

![01-limit-message-no-prefix.jpg](A3-retest/01-limit-message-no-prefix.jpg)


## A3-retest2

Retest on 2026-12-20 of branch `ticket/A3-documents-api` (commit `8be16e4`, which merges `main-9v676o`), on branch `retest/A3c`.

[Full notes and steps](A3-retest2/README.md)

**01-same-user-second-pdf-429.jpg**

![01-same-user-second-pdf-429.jpg](A3-retest2/01-same-user-second-pdf-429.jpg)

**02-reader-busy-503.jpg**

![02-reader-busy-503.jpg](A3-retest2/02-reader-busy-503.jpg)

**03-retry-after-busy-201.jpg**

![03-retry-after-busy-201.jpg](A3-retest2/03-retry-after-busy-201.jpg)


## A7

**documents-desktop.png**

![documents-desktop.png](A7/documents-desktop.png)

**documents-mobile-menu-open.png**

![documents-mobile-menu-open.png](A7/documents-mobile-menu-open.png)

**documents-mobile.png**

![documents-mobile.png](A7/documents-mobile.png)

**login-desktop.png**

![login-desktop.png](A7/login-desktop.png)

**login-mobile.png**

![login-mobile.png](A7/login-mobile.png)

**register-desktop.png**

![register-desktop.png](A7/register-desktop.png)

**register-mobile.png**

![register-mobile.png](A7/register-mobile.png)

**search-desktop.png**

![search-desktop.png](A7/search-desktop.png)

**search-mobile.png**

![search-mobile.png](A7/search-mobile.png)


## B1-retest

Branch `retest/B1` from `ticket/B1-redis` at `3ab6903`, 2026-12-20. Every number here comes from a

[Full notes and steps](B1-retest/README.md)

**01-documents-ready.jpg**

![01-documents-ready.jpg](B1-retest/01-documents-ready.jpg)

**02-first-question-miss.jpg**

![02-first-question-miss.jpg](B1-retest/02-first-question-miss.jpg)

**03-same-question-hit.jpg**

![03-same-question-hit.jpg](B1-retest/03-same-question-hit.jpg)

**04-note-deleted.jpg**

![04-note-deleted.jpg](B1-retest/04-note-deleted.jpg)

**05-after-delete-text-gone.jpg**

![05-after-delete-text-gone.jpg](B1-retest/05-after-delete-text-gone.jpg)

**06-after-delete-repeat.jpg**

![06-after-delete-repeat.jpg](B1-retest/06-after-delete-repeat.jpg)


## B1-tester

Branch `test/B1` (from `ticket/B1-redis` at `08531f4`), 2026-12-20. Every number here comes from a

[Full notes and steps](B1-tester/README.md)

**01-documents-ready.jpg**

![01-documents-ready.jpg](B1-tester/01-documents-ready.jpg)

**02-first-question-miss.jpg**

![02-first-question-miss.jpg](B1-tester/02-first-question-miss.jpg)

**03-same-question-hit.jpg**

![03-same-question-hit.jpg](B1-tester/03-same-question-hit.jpg)

**04-reworded-semantic-hit.jpg**

![04-reworded-semantic-hit.jpg](B1-tester/04-reworded-semantic-hit.jpg)

**05-liable-miss.jpg**

![05-liable-miss.jpg](B1-tester/05-liable-miss.jpg)

**06-not-liable-WRONG-semantic-hit.jpg**

![06-not-liable-WRONG-semantic-hit.jpg](B1-tester/06-not-liable-WRONG-semantic-hit.jpg)

**07-redis-frozen-still-answers.jpg**

![07-redis-frozen-still-answers.jpg](B1-tester/07-redis-frozen-still-answers.jpg)

**08-redis-frozen-documents-page.jpg**

![08-redis-frozen-documents-page.jpg](B1-tester/08-redis-frozen-documents-page.jpg)


## B2

Taken against the real stack parts: FastAPI backend (uvicorn) on a local Postgres 16 + pgvector with

[Full notes and steps](B2/README.md)

**case-detail-dark.jpg**

![case-detail-dark.jpg](B2/case-detail-dark.jpg)

**case-detail-light.jpg**

![case-detail-light.jpg](B2/case-detail-light.jpg)

**dashboard-dark.jpg**

![dashboard-dark.jpg](B2/dashboard-dark.jpg)

**dashboard-light.jpg**

![dashboard-light.jpg](B2/dashboard-light.jpg)

**dashboard-mobile.jpg**

![dashboard-mobile.jpg](B2/dashboard-mobile.jpg)

**settings-dark.jpg**

![settings-dark.jpg](B2/settings-dark.jpg)

**settings-light.jpg**

![settings-light.jpg](B2/settings-light.jpg)


## B2-retest

Branch `retest/B2` (from `ticket/B2-cases-and-pages` at `4d091db`), 2026-12-20.

[Full notes and steps](B2-retest/README.md)

**01-settings-radio-focus-dark.jpg**

![01-settings-radio-focus-dark.jpg](B2-retest/01-settings-radio-focus-dark.jpg)

**02-settings-radio-focus-after-arrow-light.jpg**

![02-settings-radio-focus-after-arrow-light.jpg](B2-retest/02-settings-radio-focus-after-arrow-light.jpg)

**03-dashboard-light.jpg**

![03-dashboard-light.jpg](B2-retest/03-dashboard-light.jpg)

**04-case-detail-dark.jpg**

![04-case-detail-dark.jpg](B2-retest/04-case-detail-dark.jpg)

**04-case-detail-light.jpg**

![04-case-detail-light.jpg](B2-retest/04-case-detail-light.jpg)

**05-dashboard-cases-failing-dark.jpg**

![05-dashboard-cases-failing-dark.jpg](B2-retest/05-dashboard-cases-failing-dark.jpg)

**05-dashboard-documents-failing-dark.jpg**

![05-dashboard-documents-failing-dark.jpg](B2-retest/05-dashboard-documents-failing-dark.jpg)


## B2-tester

Branch `test/B2` (from `ticket/B2-cases-and-pages`), 2026-12-20.

[Full notes and steps](B2-tester/README.md)

**01-dashboard-empty-dark-1280.jpg**

![01-dashboard-empty-dark-1280.jpg](B2-tester/01-dashboard-empty-dark-1280.jpg)

**02-dashboard-in-progress-dark-1280.jpg**

![02-dashboard-in-progress-dark-1280.jpg](B2-tester/02-dashboard-in-progress-dark-1280.jpg)

**03-dashboard-ready-dark-1280.jpg**

![03-dashboard-ready-dark-1280.jpg](B2-tester/03-dashboard-ready-dark-1280.jpg)

**04-case-detail-dark-1280.jpg**

![04-case-detail-dark-1280.jpg](B2-tester/04-case-detail-dark-1280.jpg)

**05-case-search-dark-1280.jpg**

![05-case-search-dark-1280.jpg](B2-tester/05-case-search-dark-1280.jpg)

**06-case-not-found-dark-1280.jpg**

![06-case-not-found-dark-1280.jpg](B2-tester/06-case-not-found-dark-1280.jpg)

**07-other-user-case-not-found.jpg**

![07-other-user-case-not-found.jpg](B2-tester/07-other-user-case-not-found.jpg)

**08-dashboard-pending-light-1280.jpg**

![08-dashboard-pending-light-1280.jpg](B2-tester/08-dashboard-pending-light-1280.jpg)

**09-dashboard-ready-after-poll-light-1280.jpg**

![09-dashboard-ready-after-poll-light-1280.jpg](B2-tester/09-dashboard-ready-after-poll-light-1280.jpg)

**10-case-detail-dark-1280.jpg**

![10-case-detail-dark-1280.jpg](B2-tester/10-case-detail-dark-1280.jpg)

**10-case-detail-dark-390.jpg**

![10-case-detail-dark-390.jpg](B2-tester/10-case-detail-dark-390.jpg)

**10-case-detail-light-1280.jpg**

![10-case-detail-light-1280.jpg](B2-tester/10-case-detail-light-1280.jpg)

**10-case-detail-light-390.jpg**

![10-case-detail-light-390.jpg](B2-tester/10-case-detail-light-390.jpg)

**10-dashboard-dark-1280.jpg**

![10-dashboard-dark-1280.jpg](B2-tester/10-dashboard-dark-1280.jpg)

**10-dashboard-dark-390.jpg**

![10-dashboard-dark-390.jpg](B2-tester/10-dashboard-dark-390.jpg)

**10-dashboard-light-1280.jpg**

![10-dashboard-light-1280.jpg](B2-tester/10-dashboard-light-1280.jpg)

**10-dashboard-light-390.jpg**

![10-dashboard-light-390.jpg](B2-tester/10-dashboard-light-390.jpg)

**10-settings-dark-1280.jpg**

![10-settings-dark-1280.jpg](B2-tester/10-settings-dark-1280.jpg)

**10-settings-dark-390.jpg**

![10-settings-dark-390.jpg](B2-tester/10-settings-dark-390.jpg)

**10-settings-light-1280.jpg**

![10-settings-light-1280.jpg](B2-tester/10-settings-light-1280.jpg)

**10-settings-light-390.jpg**

![10-settings-light-390.jpg](B2-tester/10-settings-light-390.jpg)

**11-T-B2-2-dashboard-error-shows-empty-states.jpg**

![11-T-B2-2-dashboard-error-shows-empty-states.jpg](B2-tester/11-T-B2-2-dashboard-error-shows-empty-states.jpg)


## C1

Physical run in a real browser (Playwright, pre-installed Chromium, trace off), script

[Full notes and steps](C1/README.md)

**01-documents-tag-input.jpg**

![01-documents-tag-input.jpg](C1/01-documents-tag-input.jpg)

**02-documents-list-badges-tags.jpg**

![02-documents-list-badges-tags.jpg](C1/02-documents-list-badges-tags.jpg)

**03-case-detail-badges-tags.jpg**

![03-case-detail-badges-tags.jpg](C1/03-case-detail-badges-tags.jpg)

**04-case-search-hits.jpg**

![04-case-search-hits.jpg](C1/04-case-search-hits.jpg)

**05-search-page-hits.jpg**

![05-search-page-hits.jpg](C1/05-search-page-hits.jpg)

**06-documents-light.jpg**

![06-documents-light.jpg](C1/06-documents-light.jpg)

**07-documents-mobile.jpg**

![07-documents-mobile.jpg](C1/07-documents-mobile.jpg)


## D3

Playwright (Chromium) click-through of the built app behind the real `frontend/nginx.conf` with the Content-Security-Policy: register, paste, PDF upload, search, logout, login; zero CSP violations (CC-053 criterion 4).

[Full notes and steps](D3/README.md)

**01-login.jpg**

![01-login.jpg](D3/01-login.jpg)

**02-dashboard-after-register.jpg**

![02-dashboard-after-register.jpg](D3/02-dashboard-after-register.jpg)

**03-paste-queued.jpg**

![03-paste-queued.jpg](D3/03-paste-queued.jpg)

**04-pdf-queued.jpg**

![04-pdf-queued.jpg](D3/04-pdf-queued.jpg)

**05-documents-ready.jpg**

![05-documents-ready.jpg](D3/05-documents-ready.jpg)

**06-search-result.jpg**

![06-search-result.jpg](D3/06-search-result.jpg)

**07-login-again.jpg**

![07-login-again.jpg](D3/07-login-again.jpg)

## browser-1

Screenshots from a Playwright run against the app before the cookie-based auth (A2) was merged. The run stopped early on a usage limit. Screenshots are downscaled JPEGs; a duplicate second pass was dropped. Round 2 must cover the new auth flows.

[Full notes and steps](browser-1/README.md)

**01-a01-open-app-root-redirects-to-login.jpg**

![01-a01-open-app-root-redirects-to-login.jpg](browser-1/01-a01-open-app-root-redirects-to-login.jpg)

**02-a02-register-page-filled.jpg**

![02-a02-register-page-filled.jpg](browser-1/02-a02-register-page-filled.jpg)

**03-a03-register-submit-lands-on-dashboard.jpg**

![03-a03-register-submit-lands-on-dashboard.jpg](browser-1/03-a03-register-submit-lands-on-dashboard.jpg)

**04-a04-register-duplicate-email-shows-error.jpg**

![04-a04-register-duplicate-email-shows-error.jpg](browser-1/04-a04-register-duplicate-email-shows-error.jpg)

**05-a05-login-wrong-password-shows-error.jpg**

![05-a05-login-wrong-password-shows-error.jpg](browser-1/05-a05-login-wrong-password-shows-error.jpg)

**06-a06-keyboard-login-tab-order-and-enter-submits.jpg**

![06-a06-keyboard-login-tab-order-and-enter-submits.jpg](browser-1/06-a06-keyboard-login-tab-order-and-enter-submits.jpg)

**07-a07-dashboard-page.jpg**

![07-a07-dashboard-page.jpg](browser-1/07-a07-dashboard-page.jpg)

**08-a08-documents-page-empty.jpg**

![08-a08-documents-page-empty.jpg](browser-1/08-a08-documents-page-empty.jpg)

**09-a09-search-page.jpg**

![09-a09-search-page.jpg](browser-1/09-a09-search-page.jpg)

**10-a10-settings-page.jpg**

![10-a10-settings-page.jpg](browser-1/10-a10-settings-page.jpg)

**11-a11-logo-link-goes-to-dashboard.jpg**

![11-a11-logo-link-goes-to-dashboard.jpg](browser-1/11-a11-logo-link-goes-to-dashboard.jpg)

**12-a12-pdf-upload-form-filled.jpg**

![12-a12-pdf-upload-form-filled.jpg](browser-1/12-a12-pdf-upload-form-filled.jpg)

**13-a13-pdf-uploaded-status-pending.jpg**

![13-a13-pdf-uploaded-status-pending.jpg](browser-1/13-a13-pdf-uploaded-status-pending.jpg)

**14-a14-status-after-polling-no-reload-.jpg**

![14-a14-status-after-polling-no-reload-.jpg](browser-1/14-a14-status-after-polling-no-reload-.jpg)

**15-a15-paste-text-document.jpg**

![15-a15-paste-text-document.jpg](browser-1/15-a15-paste-text-document.jpg)

**16-a16-upload-non-pdf-file-shows-error.jpg**

![16-a16-upload-non-pdf-file-shows-error.jpg](browser-1/16-a16-upload-non-pdf-file-shows-error.jpg)

**17-a17-upload-10mb-file-shows-error.jpg**

![17-a17-upload-10mb-file-shows-error.jpg](browser-1/17-a17-upload-10mb-file-shows-error.jpg)

**18-a18-submit-with-no-file-after-rejected-big-file.jpg**

![18-a18-submit-with-no-file-after-rejected-big-file.jpg](browser-1/18-a18-submit-with-no-file-after-rejected-big-file.jpg)

**19-a19-search-question-shows-answer-sources-relevance.jpg**

![19-a19-search-question-shows-answer-sources-relevance.jpg](browser-1/19-a19-search-question-shows-answer-sources-relevance.jpg)

**20-a20-keyboard-enter-submits-search.jpg**

![20-a20-keyboard-enter-submits-search.jpg](browser-1/20-a20-keyboard-enter-submits-search.jpg)

**21-a21-search-with-case-filter.jpg**

![21-a21-search-with-case-filter.jpg](browser-1/21-a21-search-with-case-filter.jpg)

**22-a22-xss-in-title-and-text-content.jpg**

![22-a22-xss-in-title-and-text-content.jpg](browser-1/22-a22-xss-in-title-and-text-content.jpg)

**23-a23-xss-doc-becomes-ready.jpg**

![23-a23-xss-doc-becomes-ready.jpg](browser-1/23-a23-xss-doc-becomes-ready.jpg)

**24-a24-xss-search-query-and-passages-render-as-text.jpg**

![24-a24-xss-search-query-and-passages-render-as-text.jpg](browser-1/24-a24-xss-search-query-and-passages-render-as-text.jpg)

**25-b01-upload-with-worker-stopped-shows-pending.jpg**

![25-b01-upload-with-worker-stopped-shows-pending.jpg](browser-1/25-b01-upload-with-worker-stopped-shows-pending.jpg)

## D3-tester

Independent Chromium run of the built app behind the repo's real nginx config, every page in light and dark, 0 CSP violations. Google Fonts hosts answered by route stubs.

[Full notes and steps](D3-tester/README.md)

**01-login-light.jpg**

![01-login-light.jpg](D3-tester/01-login-light.jpg)

**02-register-light.jpg**

![02-register-light.jpg](D3-tester/02-register-light.jpg)

**03-dashboard-light.jpg**

![03-dashboard-light.jpg](D3-tester/03-dashboard-light.jpg)

**04-paste-queued.jpg**

![04-paste-queued.jpg](D3-tester/04-paste-queued.jpg)

**05-pdf-queued.jpg**

![05-pdf-queued.jpg](D3-tester/05-pdf-queued.jpg)

**06-documents-ready-light.jpg**

![06-documents-ready-light.jpg](D3-tester/06-documents-ready-light.jpg)

**07-search-answer-light.jpg**

![07-search-answer-light.jpg](D3-tester/07-search-answer-light.jpg)

**08-case-detail-light.jpg**

![08-case-detail-light.jpg](D3-tester/08-case-detail-light.jpg)

**09-settings-light.jpg**

![09-settings-light.jpg](D3-tester/09-settings-light.jpg)

**10-dashboard-dark.jpg**

![10-dashboard-dark.jpg](D3-tester/10-dashboard-dark.jpg)

**11-documents-dark.jpg**

![11-documents-dark.jpg](D3-tester/11-documents-dark.jpg)

**12-case-detail-dark.jpg**

![12-case-detail-dark.jpg](D3-tester/12-case-detail-dark.jpg)

**13-settings-dark.jpg**

![13-settings-dark.jpg](D3-tester/13-settings-dark.jpg)

**14-search-answer-dark.jpg**

![14-search-answer-dark.jpg](D3-tester/14-search-answer-dark.jpg)

**15-login-dark-after-logout.jpg**

![15-login-dark-after-logout.jpg](D3-tester/15-login-dark-after-logout.jpg)

**16-unknown-route.jpg**

![16-unknown-route.jpg](D3-tester/16-unknown-route.jpg)

## D1

Real Gemini model through the full app: register, paste text, upload the sample PDF, search with a cited answer, second user isolation.

[Full notes and steps](D1/README.md)

**01-register.jpg**

![01-register.jpg](D1/01-register.jpg)

**02-paste-form.jpg**

![02-paste-form.jpg](D1/02-paste-form.jpg)

**03-pdf-form.jpg**

![03-pdf-form.jpg](D1/03-pdf-form.jpg)

**04-documents-ready.jpg**

![04-documents-ready.jpg](D1/04-documents-ready.jpg)

**05-search-answer.jpg**

![05-search-answer.jpg](D1/05-search-answer.jpg)

**06-second-user-not-found.jpg**

![06-second-user-not-found.jpg](D1/06-second-user-not-found.jpg)

## D1-tester

Independent real-browser run with the real Gemini model: register, logout, login, paste (hostile note), upload PDF, cited answer, Relevance 0.0% observation, XSS check, second user isolation, logout.

[Full notes and steps](D1-tester/README.md)

**01-registered-dashboard.jpg**

![01-registered-dashboard.jpg](D1-tester/01-registered-dashboard.jpg)

**02-login-form.jpg**

![02-login-form.jpg](D1-tester/02-login-form.jpg)

**03-pdf-form.jpg**

![03-pdf-form.jpg](D1-tester/03-pdf-form.jpg)

**04-documents-ready.jpg**

![04-documents-ready.jpg](D1-tester/04-documents-ready.jpg)

**05-search-answer.jpg**

![05-search-answer.jpg](D1-tester/05-search-answer.jpg)

**05b-search-answer-full.jpg**

![05b-search-answer-full.jpg](D1-tester/05b-search-answer-full.jpg)

**06-hostile-passage-rendered-as-text.jpg**

![06-hostile-passage-rendered-as-text.jpg](D1-tester/06-hostile-passage-rendered-as-text.jpg)

**07-second-user-not-found.jpg**

![07-second-user-not-found.jpg](D1-tester/07-second-user-not-found.jpg)

**08-logged-out.jpg**

![08-logged-out.jpg](D1-tester/08-logged-out.jpg)

## D6

UI redesign (sidebar layout, blue/lavender palette, dark theme, mobile): every page in light, dark and at 375 px, against the built app behind the repository nginx config and a real backend with a stub LLM. 53 of 53 checks passed, zero CSP violations, no horizontal scroll.

[Full notes and steps](D6/README.md)

**dark-case-detail.jpg**

![dark-case-detail.jpg](D6/dark-case-detail.jpg)

**dark-dashboard.jpg**

![dark-dashboard.jpg](D6/dark-dashboard.jpg)

**dark-documents.jpg**

![dark-documents.jpg](D6/dark-documents.jpg)

**dark-login.jpg**

![dark-login.jpg](D6/dark-login.jpg)

**dark-register.jpg**

![dark-register.jpg](D6/dark-register.jpg)

**dark-search-result.jpg**

![dark-search-result.jpg](D6/dark-search-result.jpg)

**dark-settings.jpg**

![dark-settings.jpg](D6/dark-settings.jpg)

**light-case-detail.jpg**

![light-case-detail.jpg](D6/light-case-detail.jpg)

**light-dashboard-empty.jpg**

![light-dashboard-empty.jpg](D6/light-dashboard-empty.jpg)

**light-dashboard.jpg**

![light-dashboard.jpg](D6/light-dashboard.jpg)

**light-documents-paste-queued.jpg**

![light-documents-paste-queued.jpg](D6/light-documents-paste-queued.jpg)

**light-documents-pdf-queued.jpg**

![light-documents-pdf-queued.jpg](D6/light-documents-pdf-queued.jpg)

**light-documents.jpg**

![light-documents.jpg](D6/light-documents.jpg)

**backend-down-reload.jpg**

![backend-down-reload.jpg](D6/backend-down-reload.jpg)

**backend-down-login.jpg**

![backend-down-login.jpg](D6/backend-down-login.jpg)

**light-login.jpg**

![light-login.jpg](D6/light-login.jpg)

**light-register.jpg**

![light-register.jpg](D6/light-register.jpg)

**light-search-result.jpg**

![light-search-result.jpg](D6/light-search-result.jpg)

**light-settings.jpg**

![light-settings.jpg](D6/light-settings.jpg)

**mobile-case-detail.jpg**

![mobile-case-detail.jpg](D6/mobile-case-detail.jpg)

**mobile-dark-search-result.jpg**

![mobile-dark-search-result.jpg](D6/mobile-dark-search-result.jpg)

**mobile-dashboard.jpg**

![mobile-dashboard.jpg](D6/mobile-dashboard.jpg)

**mobile-documents.jpg**

![mobile-documents.jpg](D6/mobile-documents.jpg)

**mobile-login.jpg**

![mobile-login.jpg](D6/mobile-login.jpg)

**mobile-menu-open.jpg**

![mobile-menu-open.jpg](D6/mobile-menu-open.jpg)

**mobile-register.jpg**

![mobile-register.jpg](D6/mobile-register.jpg)

**mobile-search-result.jpg**

![mobile-search-result.jpg](D6/mobile-search-result.jpg)

**mobile-settings.jpg**

![mobile-settings.jpg](D6/mobile-settings.jpg)
## R3

Independent retest of D8 (PDF fair share), D9 (production compose, real Docker) and D11 (U1 and R2 fixes), 2026-12-22. Real uvicorn with 2 workers, Postgres, Redis with added latency, a real Docker stack over HTTPS, Chromium at 320 px and 1100 px. 27 rows retested (all verified, with the limits listed), 7 new defects T-R3-1 to T-R3-7 (T-R3-6, a hostile many-cheap-pages PDF that starves a one-page upload, is Medium).

[Full notes and steps](R3/README.md)

**T-R2-5-search-320-case-filter.jpg**

![T-R2-5-search-320-case-filter.jpg](R3/T-R2-5-search-320-case-filter.jpg)

**T-U1-6-ui-whitespace-paste-rejected.jpg**

![T-U1-6-ui-whitespace-paste-rejected.jpg](R3/T-U1-6-ui-whitespace-paste-rejected.jpg)

**D8-ui-pdf-upload-after-rollback.jpg**

![D8-ui-pdf-upload-after-rollback.jpg](R3/D8-ui-pdf-upload-after-rollback.jpg)

**D9-https-document-ready-after-restart.jpg**

![D9-https-document-ready-after-restart.jpg](R3/D9-https-document-ready-after-restart.jpg)

**D9-https-search-result.jpg**

![D9-https-search-result.jpg](R3/D9-https-search-result.jpg)

## R2

Independent retest of the D4, D5, D6 and D7 fixes (real Postgres, Redis, uvicorn with 2 workers, worker, nginx and Chromium at 320 and 1360 px in both themes with axe), 2026-12-22. 0 overflow and 0 axe violations on 48 page states; the main flow (register, log in, paste, PDF upload, search) works.

[Full notes and steps](R2/README.md)

**T-D6-1-search-320-long-case-id.jpg**

![T-D6-1-search-320-long-case-id.jpg](R2/T-D6-1-search-320-long-case-id.jpg)

**T-D6-2-documents-320-40char-tag.jpg**

![T-D6-2-documents-320-40char-tag.jpg](R2/T-D6-2-documents-320-40char-tag.jpg)

**T-D6-6-after-retry.jpg**

![T-D6-6-after-retry.jpg](R2/T-D6-6-after-retry.jpg)

**T-D6-6-login-backend-down.jpg**

![T-D6-6-login-backend-down.jpg](R2/T-D6-6-login-backend-down.jpg)

**T-D6-6-reload-backend-down.jpg**

![T-D6-6-reload-backend-down.jpg](R2/T-D6-6-reload-backend-down.jpg)

**T-D6-7-menu-open-320.jpg**

![T-D6-7-menu-open-320.jpg](R2/T-D6-7-menu-open-320.jpg)

**T-D6-8-print-view.jpg**

![T-D6-8-print-view.jpg](R2/T-D6-8-print-view.jpg)

**T-D6-9-forced-colors-documents.jpg**

![T-D6-9-forced-colors-documents.jpg](R2/T-D6-9-forced-colors-documents.jpg)

**T-D6-9-forced-colors-search.jpg**

![T-D6-9-forced-colors-search.jpg](R2/T-D6-9-forced-colors-search.jpg)

**dashboard-light-1360.jpg**

![dashboard-light-1360.jpg](R2/dashboard-light-1360.jpg)

**dashboard-light-320.jpg**

![dashboard-light-320.jpg](R2/dashboard-light-320.jpg)

**documents-dark-1360.jpg**

![documents-dark-1360.jpg](R2/documents-dark-1360.jpg)

**documents-dark-320.jpg**

![documents-dark-320.jpg](R2/documents-dark-320.jpg)

**documents-light-1360.jpg**

![documents-light-1360.jpg](R2/documents-light-1360.jpg)

**documents-light-320.jpg**

![documents-light-320.jpg](R2/documents-light-320.jpg)

**flow-01-registered-dashboard.jpg**

![flow-01-registered-dashboard.jpg](R2/flow-01-registered-dashboard.jpg)

**flow-02-documents-ready.jpg**

![flow-02-documents-ready.jpg](R2/flow-02-documents-ready.jpg)

**flow-03-search-result.jpg**

![flow-03-search-result.jpg](R2/flow-03-search-result.jpg)

**search-dark-1360.jpg**

![search-dark-1360.jpg](R2/search-dark-1360.jpg)

**search-dark-320.jpg**

![search-dark-320.jpg](R2/search-dark-320.jpg)

**search-light-1360.jpg**

![search-light-1360.jpg](R2/search-light-1360.jpg)

**search-light-320.jpg**

![search-light-320.jpg](R2/search-light-320.jpg)

**search-result-dark-1360.jpg**

![search-result-dark-1360.jpg](R2/search-result-dark-1360.jpg)

**search-result-dark-320.jpg**

![search-result-dark-320.jpg](R2/search-result-dark-320.jpg)

**search-result-light-1360.jpg**

![search-result-light-1360.jpg](R2/search-result-light-1360.jpg)

**search-result-light-320.jpg**

![search-result-light-320.jpg](R2/search-result-light-320.jpg)

## R1

Real Chromium (Playwright) against a local stack with the stub LLM on 2026-12-22 (retest R1): register, log out, log in, paste text, upload the sample PDF, search with "Match n of N" labels and no relevance percentage, second-user isolation, log out.

[Full notes and steps](R1/README.md)

**01-registered-dashboard.jpg**

![01-registered-dashboard.jpg](R1/01-registered-dashboard.jpg)

**02-login-form.jpg**

![02-login-form.jpg](R1/02-login-form.jpg)

**03-pdf-form.jpg**

![03-pdf-form.jpg](R1/03-pdf-form.jpg)

**04-documents-ready.jpg**

![04-documents-ready.jpg](R1/04-documents-ready.jpg)

**05-search-match-n-of-N.jpg**

![05-search-match-n-of-N.jpg](R1/05-search-match-n-of-N.jpg)

**05b-search-full.jpg**

![05b-search-full.jpg](R1/05b-search-full.jpg)

**06-second-user-not-found.jpg**

![06-second-user-not-found.jpg](R1/06-second-user-not-found.jpg)

**07-logged-out.jpg**

![07-logged-out.jpg](R1/07-logged-out.jpg)

## D4-tester

Batch D4 (backend defects), independent tester. No UI is touched, so there are no screenshots: the evidence is
scripts and their recorded output against real services (Postgres + pgvector, Redis, uvicorn with 2 workers).

[Full notes](D4-tester/README.md) · [measurements](D4-tester/results.txt) · [guard attack output](D4-tester/guard_attack.txt)

## D6-tester

Independent browser run on the UI redesign: width matrix 320 to 1920 px in both themes, axe-core, keyboard, forced colors, print, zoom, stopped backend, XSS payloads, PDF and paste flow.

[Full notes and steps](D6-tester/README.md)

**T-D6-1-search-320-overflow.jpg**

![T-D6-1-search-320-overflow.jpg](D6-tester/T-D6-1-search-320-overflow.jpg)

**T-D6-2-documents-320-long-tag.jpg**

![T-D6-2-documents-320-long-tag.jpg](D6-tester/T-D6-2-documents-320-long-tag.jpg)

**T-D6-6-backend-down-login.jpg**

![T-D6-6-backend-down-login.jpg](D6-tester/T-D6-6-backend-down-login.jpg)

**T-D6-8-print-view.jpg**

![T-D6-8-print-view.jpg](D6-tester/T-D6-8-print-view.jpg)

**backend-down-documents-cached.jpg**

![backend-down-documents-cached.jpg](D6-tester/backend-down-documents-cached.jpg)

**backend-down-reload-login.jpg**

![backend-down-reload-login.jpg](D6-tester/backend-down-reload-login.jpg)

**backend-down-search-submit.jpg**

![backend-down-search-submit.jpg](D6-tester/backend-down-search-submit.jpg)

**case-100-char-id-320.jpg**

![case-100-char-id-320.jpg](D6-tester/case-100-char-id-320.jpg)

**case-not-found.jpg**

![case-not-found.jpg](D6-tester/case-not-found.jpg)

**dark-dashboard-1920.jpg**

![dark-dashboard-1920.jpg](D6-tester/dark-dashboard-1920.jpg)

**dark-dashboard-320.jpg**

![dark-dashboard-320.jpg](D6-tester/dark-dashboard-320.jpg)

**dark-documents-768.jpg**

![dark-documents-768.jpg](D6-tester/dark-documents-768.jpg)

**dark-search-375.jpg**

![dark-search-375.jpg](D6-tester/dark-search-375.jpg)

**empty-dashboard.jpg**

![empty-dashboard.jpg](D6-tester/empty-dashboard.jpg)

**empty-documents.jpg**

![empty-documents.jpg](D6-tester/empty-documents.jpg)

**empty-search.jpg**

![empty-search.jpg](D6-tester/empty-search.jpg)

**flow-documents-ready.jpg**

![flow-documents-ready.jpg](D6-tester/flow-documents-ready.jpg)

**flow-search-match-n-of-N.jpg**

![flow-search-match-n-of-N.jpg](D6-tester/flow-search-match-n-of-N.jpg)

**forced-colors-dashboard.jpg**

![forced-colors-dashboard.jpg](D6-tester/forced-colors-dashboard.jpg)

**forced-colors-documents.jpg**

![forced-colors-documents.jpg](D6-tester/forced-colors-documents.jpg)

**impl-dashboard-dark-1360.jpg**

![impl-dashboard-dark-1360.jpg](D6-tester/impl-dashboard-dark-1360.jpg)

**impl-dashboard-light-1360.jpg**

![impl-dashboard-light-1360.jpg](D6-tester/impl-dashboard-light-1360.jpg)

**impl-search-light-1360.jpg**

![impl-search-light-1360.jpg](D6-tester/impl-search-light-1360.jpg)

**login-320.jpg**

![login-320.jpg](D6-tester/login-320.jpg)

**mid-session-401-redirect.jpg**

![mid-session-401-redirect.jpg](D6-tester/mid-session-401-redirect.jpg)

**mockup-dashboard-1360.jpg**

![mockup-dashboard-1360.jpg](D6-tester/mockup-dashboard-1360.jpg)

**mockup-search-1360.jpg**

![mockup-search-1360.jpg](D6-tester/mockup-search-1360.jpg)

**settings-1024.jpg**

![settings-1024.jpg](D6-tester/settings-1024.jpg)

**skip-link-focused.jpg**

![skip-link-focused.jpg](D6-tester/skip-link-focused.jpg)

**upload-150-char-filename.jpg**

![upload-150-char-filename.jpg](D6-tester/upload-150-char-filename.jpg)

**xss-search-rendered-as-text.jpg**

![xss-search-rendered-as-text.jpg](D6-tester/xss-search-rendered-as-text.jpg)


## D9

Production compose over HTTPS (self-signed certificate, nginx terminating TLS), Playwright click-through: register, paste text, wait for `ready`, search, log out; plus the TLS check and API smoke logs and what could and could not be run with Docker in the sandbox.

[Full notes and steps](D9/README.md)

**01-register-https.jpg**

![01-register-https.jpg](D9/01-register-https.jpg)

**02-dashboard.jpg**

![02-dashboard.jpg](D9/02-dashboard.jpg)

**03-document-ready.jpg**

![03-document-ready.jpg](D9/03-document-ready.jpg)

**04-search-result.jpg**

![04-search-result.jpg](D9/04-search-result.jpg)

**05-logged-out.jpg**

![05-logged-out.jpg](D9/05-logged-out.jpg)

## D8-tester

Independent test of the global fair share of PDF reader time (T-A3-14, D8). No UI is touched, so there are no screenshots: the evidence is load runs against real services (uvicorn with 2 workers, Postgres, Redis, a reduced nginx, the 610,929-byte hostile PDF and a 100-page honest PDF) and 160 runs of a flaky test with and without added Redis latency. Defects T-D8-1 to T-D8-5 in `docs/REQUIREMENTS.md`.

[Full notes and tables](D8-tester/README.md) · [summary of all runs](D8-tester/results/summary.txt) · [flake loops](D8-tester/results/flake.txt) · [limiter race histogram](D8-tester/results/flake_limiter.txt) · [kill -9](D8-tester/results/kill9.txt) · [nginx spoofing](D8-tester/results/nginx_spoof.txt)
## D9-tester

Tester run of the production compose over HTTPS: TLS scan, header forgery, cookies and CSRF, ACME path, secrets, exposure, restart and redeploy behaviour, certificate replacement, plus a Chromium click-through over HTTPS. Defects T-D9-1 to T-D9-10.

[Full notes and steps](D9-tester/README.md)

**01-http-entry-lands-on-https-login.jpg**

![01-http-entry-lands-on-https-login.jpg](D9-tester/01-http-entry-lands-on-https-login.jpg)

**02-registered-dashboard.jpg**

![02-registered-dashboard.jpg](D9-tester/02-registered-dashboard.jpg)

**03-logged-in-again.jpg**

![03-logged-in-again.jpg](D9-tester/03-logged-in-again.jpg)

**04-pasted-text-ready.jpg**

![04-pasted-text-ready.jpg](D9-tester/04-pasted-text-ready.jpg)

**05-pdf-selected.jpg**

![05-pdf-selected.jpg](D9-tester/05-pdf-selected.jpg)

**06-after-pdf-upload.jpg**

![06-after-pdf-upload.jpg](D9-tester/06-after-pdf-upload.jpg)

**07-search-answer.jpg**

![07-search-answer.jpg](D9-tester/07-search-answer.jpg)

**08-after-logout-back.jpg**

![08-after-logout-back.jpg](D9-tester/08-after-logout-back.jpg)
## U1-tester

Batch U1 (CC-091, CC-104, CC-110, CC-111, CC-113, CC-114), independent tester. No UI is touched, so there are no
screenshots: the evidence is probes and recorded output against real services (Postgres + pgvector, Redis,
RabbitMQ, uvicorn, the worker, nginx, the real models). The test split was not run.

[Full notes](U1-tester/README.md) · [guard attacks](U1-tester/02_guard_lock_attacks.txt) · [mutation tests](U1-tester/10_mutation_tests.txt) · [live observability runs](U1-tester/13_live_metrics.txt)

## R4
Independent retest R4 (D13 fixes T-R3-1..5, 7 a to c; D8 fix batch 2, T-R3-6 and T-D8-3), plus a reproduction of the intermittent CI failure of the HTTPS click-through. Real Chromium (Playwright, `--trace off`) against the Vite dev server and a real API (paste whitespace, zero-width and control characters, upload a 100-page PDF, Search at 320 px with long case ids), and a 100-iteration logout loop against the built frontend behind nginx with TLS. New defects T-R4-1 to T-R4-7 (control-character text accepted, two `tls_bootstrap.sh` signal gaps, 16-bit label tag collision, the logout race behind the CI flake, files that start fast then slow down beat the projected-finish rule).

[Notes](R4/README.md) · [zero-width paste rejected](R4/T-R3-3-ui-zero-width-paste-rejected.jpg) · [control characters accepted](R4/T-R4-1-ui-control-chars-paste-accepted.jpg) · [PDF upload](R4/D8-ui-pdf-upload-100-pages.jpg) · [Search at 320 px](R4/T-R3-4-search-320-case-filter.jpg)

