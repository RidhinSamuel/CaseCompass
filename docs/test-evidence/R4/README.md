# R4: independent retest of D13 (T-R3-1..5, T-R3-7 a to c) and of the D8 fix batch 2 (T-R3-6, T-D8-3)

Independent tester (not the developer), 2026-12-23, branch `retest/R4` from `main-9v676o` at `f2b782a`. No application or test
code was changed. Verdicts per row are in `docs/REQUIREMENTS.md` (text starting `Retested ok (R4)`); new defects are T-R4-1 to
T-R4-7 there, with strict xfail tests in `backend/tests/unit/test_r4_tester.py` and `frontend/tests/R4.tester.test.tsx`
(`it.fails`).

Setup: own Postgres 16 + pgvector cluster (port 15444, databases `case_r4`, `case_r4_test`), own Redis (port 16394, db 3, 5, 6), own
RabbitMQ node (port 15674, queue `cc.r4.ingest`, never the default queue), real uvicorn with 2 workers at the defaults, the local
embedding model in the worker, Vite dev server on 5173 for the browser runs, nginx 1.24 with the production TLS server block for the
logout race. Python 3.11, Chromium 158 (Playwright 1.63, `--trace off`). The box has 4 cores and is shared with other agents. Before
every load run `scripts/waitquiet.sh` waited until the whole box used at most 35 % CPU over 4 s; in the final series it was 0 to
4 % before every run (`results/*.load`); the load average during a run is 2.2 to 2.8 and comes from the run itself (attackers,
harness and up to 4 reader processes). A first attempt on a box loaded by other agents (CPU burners, load average 4 to 10) is
kept apart in `results/loaded_box_first_attempt/`: the honest file needed 11 to 46 s at 3 addresses and 117 to 134 s at 8.

## Verdicts

| Row | Verdict | Evidence |
|---|---|---|
| T-R3-1 path scan | **Retested ok** | `results/probe_path.txt`: 20 shapes (UTF-16 LE/BE without BOM, with CJK text, CRLF, UTF-32, stray NUL, NULs inside the path, latin-1, URL-encoded) |
| T-R3-2 redaction | **Retested ok**, 3 fringe forms in T-R4-7 | `results/probe_redact.txt` (52 forms) |
| T-R3-3 invisible-only text | **Retested ok** for whitespace and Cf; **T-R4-1** for control characters | `results/probe_zw.txt` (API), `T-R3-3-ui-zero-width-paste-rejected.jpg` |
| T-R3-4 case-filter labels | **Retested ok** for the reported pair; **T-R4-4** (16-bit tag collision) | `T-R3-4-search-320-case-filter.jpg`, `results/pw_ui.txt` |
| T-R3-5 bootstrap interrupt | **Retested ok** for Ctrl-C, SIGTERM; **T-R4-2**, **T-R4-3** | `results/probe_bootstrap.txt` (stub `docker`) |
| T-R3-7 a, b, c | **Retested ok** | `results/probe_gitignore.txt`, `probe_path.txt`, `probe_out_guard.txt` and the CLI |
| T-R3-6 many cheap pages | **Retested ok** for the reported file; **T-R4-6** (Medium) for files that start fast and slow down | `results/summary_victim.txt`, `summary_variants.txt` |
| T-D8-3 honest 100-page file | **Retested ok with limits** (files of 4 to 5 s alone are unreliable, before and after batch 2) | `results/summary_big.txt`, `summary_bigr3.txt`, `summary_bigmine.txt`, `summary_ab_*.txt` |
| CI flake "Browser click-through over HTTPS" | **Real race found**, T-R4-5 | `results/flake_summary.txt`, `results/flake/*.json` |

## D8 (T-R3-6, T-D8-3): what was run

`scripts/td8.py` (the D8-tester / R3 harness, one option `--attack-file`), `run_series.sh`, `serve.sh`, `runall.sh`. Every client has its own
`127.x.y.z` address; attackers use 2 loops per address; the victim uploads a one-page PDF every 0.5 s for 30 s (3 runs per
scenario) or the honest 100-page file with a retry every 5 s (`Retry-After`).

Files (`scripts/genhostile.py`, `genpages.py`, `gen_honest.py`, `genseg.py`; read time per page with `timepages.py`):

| File | Pages | Read time alone |
|---|---|---|
| `hostile.pdf` one page, 200 MB of operators | 1 | 9 s |
| `many400.pdf` (`genpages.py 400 0.5 text`) | 400 cheap | 8.2 s |
| `v1.pdf` `3x0.001,3x42` | 3 cheap, 3 x 1.7 s | 5.0 s |
| `v1b.pdf` `3x0.001,4x42` | 3 cheap, 4 x 1.9 s | 7.4 s |
| `v2.pdf` `3x0.001,2x42` | 3 cheap, 2 x 2 s | 4.0 s |
| `v3.pdf` `200x0.001,6x20,194x0.001` | slow window in the middle | 6.8 s |
| `v4.pdf` `3x0.001,1x150` | 3 cheap, then one page of 9 s | 9.1 s |
| `v6.pdf` `4x0.001,7x28` | 4 cheap, 7 x 1.1 s | 7.8 s |
| developer's `honest100.pdf` (115,321 bytes) | 100 | 3.2 s |
| R3 tester's `honest100.pdf` (155,397 bytes) | 100 | 5.1 s |
| this tester's `honest100.pdf` (167,140 bytes, `gen_honest.py`) | 100 | 4.4 s |

Page count that lies: MuPDF reads only as many pages as the page tree declares. `genseg.py out.pdf 3x0.001,20x25 3` (a `/Count` of 3
over 23 kids) reads 3 pages in 0.01 s; a `/Count` of 400 over 5 kids raises `Invalid number of pages` at open (the API answers `422`
"not a valid or readable PDF"). The `N` and `P` lines come from the child's own stdout; the result is one JSON line, so the PDF text
cannot forge them. A low count therefore gives the attacker nothing; the way to earn grace is to make the first pages cheap (T-R4-6).

### One-page victim (`201` of attempts per run, 3 runs)

| Attacker file | 16 addresses | 32 addresses |
|---|---|---|
| one-page bomb (control) | 8/8, 10/11, 11/12 (median 0.75 to 0.88 s) | 3/4, 2/3, 5/6 |
| `many400.pdf` (T-R3-6) | 12/12, 12/12, 9/9 (0.67 to 0.74 s) | 5/5, 5/6, 6/7 |

Before the fix (R3): `many400.pdf` 0/2 to 2/2 at 16, 0/2 at 32. T-R3-6 is fixed for that file.

### New variants (2 runs each, `results/summary_variants.txt`)

| Attacker file | 16 addresses | 32 addresses |
|---|---|---|
| `v1` | 5/6, 5/6 (median 2.1, 2.2 s) | **0/2, 0/2** |
| `v2` | 6/6, 4/5 (about 2 s) | not run |
| `v1b` | 6/6, 6/7 | not run |
| `v3` | **2/2, 2/2 (every `201` after 14.6 to 14.8 s)** | 1/2, **0/2** |
| `v4` (control, stuck in one page) | 4/4 (median 4.7 s), 3/4 | not run |
| `v6` | 3/4, 3/4 | **0/2, 0/2** |

Defect T-R4-6. The strict xfail test uses a stand-in reader (`N 6`, three instant `P`, then one every 0.42 s, 32 addresses, scaled
1/4): the victim is served 1 time in 10 s, the same reader without `P` lines 13 times, and 16 addresses 9 against 24.

### Honest 100-page file (time to `201`, retry every 5 s, flooding with the single-page bomb)

| Addresses | developer's file, 3 runs | R3 tester's file (5.1 s alone) | this tester's file (4.4 s alone) |
|---|---|---|---|
| 3 | 3.9, 3.9, 4.0 s | not run | not run |
| 8 | 8.5, 9.2, 9.0 s | 10.9, 46.9 s (3 tries) | 31.7 s (2 tries), 9.6 s |
| 16 | 18.2, 17.7, 18.2 s | 19.2 s, never in 150 s (9 tries) | 17.0, 19.0 s |
| 32 | 18.1, 25.3 s (2 tries), 17.9 s | not run | not run |
| 64 | 16.9, 17.6, 24.3 s (2 tries) | not run | not run |

Honest file at 16 addresses flooding `v1`: 25.8 and 24.3 s (2 tries); flooding `many400`: 17.1 and 17.5 s.

A/B on the R3 tester's file, three alternating rounds (`scripts/runab.sh`; code at `58ab667`, before the T-R3-6 fix, against this code):

| Addresses | before the fix | this code |
|---|---|---|
| 8 | 10.7, 10.9, 41.5 s | 8.9, 92.5, 92.6 s |
| 16 | 17.3, 19.0, never in 150 s | 17.7, 104.5, 16.7 s |

Both versions are unreliable for a file that needs 4 to 5 s alone on this box (the read has to finish inside the 8 s express box while
four readers share four cores); the new code was worse in this sample (n = 3), which cannot be separated from noise.

## D13: what was run

- `scripts/probe_path.py` (20 path shapes through `user_path_hits`), `scripts/probe_redact.py` (52 redaction forms), `scripts/probe_zw.py` (API, 33
  texts), `scripts/probe_bootstrap.py` (stub `docker`: SIGINT/SIGTERM/SIGHUP to the group and to the PID, a late trap after certbot
  succeeded), `git check-ignore` for 24 names (`results/probe_gitignore.txt`), `scripts/probe_out_guard.py` (17 `--out` cases, nothing
  written) and the real `python -m eval.run` for three refusals.
- `scripts/pw_ui.js`: Chromium: register, log in, paste whitespace / zero-width / soft hyphen / control characters / normal text,
  upload the 100-page PDF, then Search at 320 px with four long case ids (output in `results/pw_ui.txt`).
- Backend unit suite on this branch: 1285 passed, 3 skipped, 10 xfailed (the new strict xfails), 1 failed
  (`test_check_is_linear_on_adversarial_input[1,]`, a 0.5 s wall-clock limit; passes alone 3 of 3, fails in the full run, T-R4-7 d).
  `ruff check app tests eval` clean. Frontend `vitest run`: 24 files, 140 tests passed (the `it.fails` of T-R4-4 included).

## CI flake "Browser click-through over HTTPS" (a developer works on it in batch D14; nothing was fixed here)

The real race: `e2e/tests/tls.spec.ts` ends with `click('Log out')` and then `page.goto('/documents')`. `Navbar.handleLogout` awaits
`POST /api/auth/logout` and navigates to `/login` afterwards. When the `goto` commits first, the browser cancels the logout fetch
(nginx logs `499`), the cookie-clearing `Set-Cookie` is lost, the server has revoked the refresh token (100 of 101) but the browser
keeps `cc_access` and `cc_refresh`, `/api/auth/me` succeeds and the SPA stays on `/documents`: the exact symptom of run 51188792542.

Reproduction (`scripts/flake_logout.js`, `runflake.sh`, `flake_all.sh`, `nginx.flake.conf.in`): the built frontend (`npm run build`)
behind nginx with the production TLS server block (self-signed certificate, port 15443, security headers, `Secure` cookies), a real
backend (`APP_ENV=production`, 2 workers, Redis), Chromium, register once, then per iteration a fresh context: log in, open
`/documents`, click Log out, `goto('/documents')`, expect `/login` within 5 s. 100 iterations per row.

| Condition | stuck on `/documents` |
|---|---|
| nothing added (load average 1.5) | 0 / 100 |
| 4 busy loops of CPU load (load average 6.4) | 2 / 100 |
| 10 ms delay per direction between nginx and the API (`delay_proxy.py`) | 100 / 100 |
| 30 ms delay, but the test waits for `/login` before the `goto` | 0 / 50 |
| first probes, 8 iterations: browser-side delay of `/api/auth/logout` 30 / 80 / 150 / 300 ms | 7, 8, 8, 8 of 8 |
| first probes, 8 iterations: proxy delay 10 / 30 / 75 ms per direction | 3, 8, 8 of 8 |

So the race exists in the test (and in the app for a tab closed within the logout round trip); the margin is a few milliseconds, so
an occasional slow CI step reproduces the 1-in-many failure. The test fix is to wait for the logout before navigating; the app can
send the logout with `keepalive`. Not verified: the real CI runner and the docker-compose stack (nginx and API were started directly on
this box).

## Screenshots

| File | What was clicked | Result |
|---|---|---|
| `T-R3-3-ui-zero-width-paste-rejected.jpg` | register, log in, Documents, Paste text, title and text of zero-width characters, submit | red message "Upload failed: Value error, raw_text must contain visible text, not only whitespace or invisible characters" |
| `T-R4-1-ui-control-chars-paste-accepted.jpg` | same form, text `\x01\x02\x03` | no error, the document is created (T-R4-1) |
| `D8-ui-pdf-upload-100-pages.jpg` | Upload PDF, the 100-page file, submit | no error, the document is listed |
| `T-R3-4-search-320-case-filter.jpg` | create four documents with long case ids, open Search at 320 px | no horizontal scroll; the four option labels (text in `results/pw_ui.txt`): `#dbc1`, `#5b81` distinct, but `av` and `dv` both `#3662` (T-R4-4) |

The Search answer itself (LLM) was not part of this retest; the worker was not running during the UI run, so the pasted documents stay `pending`.

## What I could not verify

Let's Encrypt (stub only); the real CI runner and the Docker compose stack (processes started directly); the worker path of an
already stored invisible-only text (unit test only); `T-R3-7 (d)` and `(e)` (accepted by the developer); a quiet box beyond 0 to 4 % CPU
before each run (during a run the harness itself loads the box); more than 2 runs per variant of T-R4-6 and 3 per honest-file cell
(n is small; the 0/2 cells are consistent across the 2 runs and with the stand-in test, not a rate).
