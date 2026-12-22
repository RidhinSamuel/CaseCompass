# A5 tester: browser evidence (CC-120, CC-121, CC-123, CC-125, CC-126, T-A5-1, T-A5-2)

Run on 2026-12-22 by the independent A5 tester. Script: `run_a5_browser.js` (Playwright 1.63, Chromium, tracing never started).
Result of the run: `run_results.json` (18 of 18 checks passed). Images are JPEG, 1280 px wide.

Stack under test: branch `ticket/A5-security-suites` (4d7a8b6); API `uvicorn --workers 2` (two real worker processes, Redis-backed limiter) on Postgres 16 + pgvector; ingestion by a small poller that calls the real `process_document` with the real local embedder (RabbitMQ was not running); Vite dev server proxying `/api`. Default limits: `LOGIN_RATE_LIMIT_PER_MINUTE=5`. The IP limiter is keyed on the browser's address, so the lockout covers every account from this machine, not only the one under attack.

Re-run: start the stack as above, then `NODE_PATH=/opt/node-tools/node_modules BASE=http://127.0.0.1:5766 node run_a5_browser.js` (takes about 2 minutes: it waits out the lockout window).

| Screenshot | What was done | Expected | Actual |
|---|---|---|---|
| `01-register-form-filled.jpg` | Opened `/register`, typed name, email and password | Form filled | As expected |
| `02-after-register-dashboard.jpg` | Clicked the register button | Account created, dashboard shown | Dashboard of the new user |
| `03-login-first-wrong-password.jpg` | Fresh browser (no cookies), `/login`, wrong password, Sign In | Invalid credentials message | "Invalid credentials" shown |
| `04-login-locked-after-6-failures.jpg` | Failed the login 6 times from the login page | 5th still `401`, 6th `429` with a wait time shown | Red box: "Too many failed login attempts. Try again in 53 seconds." |
| `05-login-right-password-refused-while-locked.jpg` | Typed the RIGHT password while locked | Still refused, stays on `/login` | Same lockout message, not logged in |
| `06-login-success-after-wait.jpg` | Waited the advertised time plus 3 s, signed in again | Login works | Dashboard of the user |
| `07-paste-text-accepted.jpg` | Documents page, "Paste text", title, case id, text, "Queue Ingestion Job" | Accepted | Success message shown |
| `08-upload-normal-pdf.jpg` | "Upload PDF", chose `sample-sale-agreement.pdf` (2 pages) | Accepted, all pages read | "Document uploaded: text read from all 2 pages." |
| `09-upload-garbage-bytes-named-pdf.jpg` | Chose 2 KB of random text named `broken.pdf` | Refused with a readable message, nothing stored | "Upload failed: File content is not a valid PDF" |
| `10-upload-path-name.jpg` | Chose a valid PDF whose file name is `../../etc/passwd.pdf` | Accepted; stored name has no path | Accepted |
| `11-upload-markup-name.jpg` | Chose a valid PDF named `<script>alert(1)</script>.pdf` | Accepted, no script runs | Accepted, no dialog fired (script counted dialogs: 0) |
| `12-documents-list-statuses-and-stored-names.jpg` | Documents list after ingestion | All `READY`; stored names are base names only | Names shown: `script>.pdf`, `passwd.pdf`, `sample-sale-agreement.pdf` (the text is rendered as plain text) |
| `13-search-results.jpg` | AI Search: "What compensation must the builder pay for delay in possession?" | Answer with citations and the user's own passages | Answer `[1]` and 4 passages, all of this user's documents |
| `14-user-B-opens-user-A-case-url.jpg` | Second browser context, user B registered and signed in, opened `/cases/A5-CASE` (A's case id) | Not-found page | "Case not found. There is no case with this ID in your account." |
| `15-user-B-opens-user-A-document-api-url.jpg` | User B opened `/api/documents/<A's document id>` | `404`, no data of A | `{"detail":"Document not found"}` (status 404, same as an unknown id) |
| `16-user-B-documents-list-empty.jpg` | B's Documents page | No documents | "No documents uploaded yet" (`GET /api/documents` returned `[]`) |
| `17-user-B-search-finds-nothing-of-A.jpg` | B ran the same question | No passage of A's text | None of A's text shown |

Not covered by the browser run (see the A5 tester report): two-worker lockout without a browser (60 wrong guesses from 10 threads over 2 uvicorn workers gave exactly 5 `401` and 55 `429`), Redis stopped mid-run (falls back to per-process counting, no `500`), `clean_filename` edge cases, planted-secret scan with gitleaks 8.18.4.
