# R2 retest: D4, D5, D6 and D7 defect fixes (independent tester)

Retester run, 2026-12-22, branch `retest/R2` from `origin/main-9v676o` (dc8b926). Real stack: Postgres 16 + pgvector (database at
migration head), Redis 7 (own instance), RabbitMQ, uvicorn with 2 workers, the real ingest worker with the local embedding model,
the built frontend served by nginx with the repository's `nginx.conf` and `security-headers.conf` (only port, root and upstream
changed), Chromium 1243 through Playwright (`--no-sandbox`, trace off), axe-core. The LLM is a stub (`scripts/stub_llm.py` returns
the text of a file, so right and wrong answers can be fed to the real search route; dummy key). No Docker, no real model. The sandbox
cannot reach Google Fonts, so the fallback font was used (axe fetches the stylesheet and trips `connect-src`; a tool artefact).
Scripts hold absolute scratch paths of the tester's machine; they are kept as the record of what was run.

Verdict per row is in `docs/REQUIREMENTS.md` (status "Retested ok (R2)" plus an "R2 retest" sentence with the numbers). All 31 rows
retested are ok for the scenario they reported. Five new defects were found, none High: T-R2-1 to T-R2-5 (strict xfail tests:
`backend/tests/unit/test_r2_tester.py` and `frontend/tests/R2.tester.test.tsx`).

## Browser run (D6 and the main flow)

Matrix: dashboard, documents (40-character tag), case page with a 100-character id and a normal one, search, search with a result,
settings, each at 320 and 1360 px in light and dark: page overflow and axe (wcag2a/aa, 21a/aa, 22aa, best-practice). Result: overflow
0 px and 0 axe violations on all 48 page states (`ui_matrix.txt`, `ui_matrix.json`; a control run proves axe reports an injected defect).
Also clicked: register, log out, log in, paste text, upload the sample PDF, wait for both documents to be `ready`, search with a result
(`flow-*.jpg`); keyboard menu at 320 px, skip link, print, forced colors, placeholder contrast, backend stopped and restarted
(`ui2.txt`, `ui3.txt`).

| File | What it shows |
|---|---|
| `flow-01-registered-dashboard.jpg`, `flow-02-documents-ready.jpg`, `flow-03-search-result.jpg` | Register, paste + PDF upload both `ready`, search answer and passages |
| `dashboard-light-320.jpg`, `dashboard-light-1360.jpg` | Dashboard |
| `documents-light-320.jpg`, `documents-dark-320.jpg`, `documents-light-1360.jpg`, `documents-dark-1360.jpg` | Documents, 40-character tag, both themes |
| `search-*-320.jpg`, `search-*-1360.jpg`, `search-result-*-320.jpg`, `search-result-*-1360.jpg` | Search and search with an answer, both themes |
| `T-D6-1-search-320-long-case-id.jpg` | T-D6-1: no sideways scroll with a 100-character case id |
| `T-D6-2-documents-320-40char-tag.jpg` | T-D6-2 |
| `T-D6-6-login-backend-down.jpg`, `T-D6-6-reload-backend-down.jpg`, `T-D6-6-after-retry.jpg` | T-D6-6: "Cannot reach the server", alert with Retry, recovery |
| `T-D6-7-menu-open-320.jpg` | T-D6-7 menu open at 320 px |
| `T-D6-8-print-view.jpg` | T-D6-8 print media emulation (full page) |
| `T-D6-9-forced-colors-documents.jpg`, `T-D6-9-forced-colors-search.jpg` | T-D6-9 forced-colors emulation |

## Backend, eval and checker runs

| File | What it shows |
|---|---|
| `d4_spray_correct.txt` | T-R1-2, T-D4-4: 150-guess spray, parallel correct logins (`scripts/d4.py`) |
| `d4_kill.txt` | T-D4-1: `kill -9` of a real worker during 40 parallel logins, three rounds (`scripts/d4.py kill`) |
| `llm_cap.txt` | T-D4-5: LLM cap with Redis at +100 ms |
| `guard.txt`, `fillers.txt` | T-D4-2 (wording guard attack), T-D4-3 (filler case ids through the API) |
| `d5.txt`, `d5b.txt` | T-D5-1 to T-D5-5: guard lock sequences, threads and processes, interrupted writes; `load_questions` attacks |
| `d7lim.txt` | T-D7-2, T-D7-8 on a real Redis (paused, flushed, two processes) |
| `d7ans.txt`, `d7b.txt`, `d7dates.txt`, `d7d.txt`, `d7e2e.txt` | T-D7-3..7, 9, 10: my own correct and wrong answers, dates, durations, derived totals; linearity table; the same through `/api/search` |

Local suites on this head: `tests/unit` 1,165 passed, 2 skipped before the new tests were added.

## Not verified

- A real model answer (stub only); the Zalando Sans font (offline); the overview PDF (not regenerated, not touched).
- T-D6-9 and the print output were judged by computed style and an emulated media type, not on a physical printer or a Windows high-contrast display.
- The functional and security suites and the CI run were not re-run by the retester.
- T-D4-4's margin trade-off (8 simultaneous logins per IP) is by design, not judged.
