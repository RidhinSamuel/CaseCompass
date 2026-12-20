# Retest evidence: batch A3, second round (defects T-A3-7 to T-A3-10, T-B2-6)

Retest on 2026-12-20 of branch `ticket/A3-documents-api` (commit `8be16e4`, which merges `main-9v676o`), on branch `retest/A3c`.

| File | Shows |
|---|---|
| `01-same-user-second-pdf-429.jpg` | T-A3-7. The user already has PDFs being read (6 background uploads of the 200 MB bomb from the same browser session: 2 got a slot, one per API process, 4 got `429`). A normal one-page PDF uploaded from the Documents page gets `429` with `Retry-After: 5`, and the page shows "Upload failed: Another PDF of yours is still being read; wait for it to finish and try again". The title and file stay in the form |
| `02-reader-busy-503.jpg` | T-A3-7. Six other accounts each upload two bombs, so every reader slot of both API processes is taken. A new user's normal PDF gets `503` with `Retry-After: 5` after 1.5 s (through the Vite proxy) and the page shows "Upload failed: The PDF reader is busy right now; try again in a few seconds" |
| `03-retry-after-busy-201.jpg` | The same user uploads again after the bombs finish: `201`, "Document uploaded: text read from all 1 pages" |

Setup: Playwright driving the pre-installed Chromium (no trace), 1280 x 900 JPEG screenshots; API `uvicorn` with 2 workers (Python 3.11, default PDF settings: 30 s box, 220 MB, 2 slots per process, 1 per user, 1 s wait) on Postgres 16 + pgvector and a local RabbitMQ; Vite dev server proxying `/api`. The text "Value error" is not in the page.

Measurements behind the verdicts (real uvicorn, 2 workers, defaults unless noted; the hostile PDFs were built for this retest):

- Files: 200 MB bomb (509,211 bytes, one page whose Flate content stream inflates to 200 MB; a valid PDF, read in about 12 s and stored), memory bomb (1,566,068 bytes, one 1.5 GB string literal), 100-page text PDF (81,918 bytes), 300-page PDF with a 300 x 300 JPEG on every page (7,356,958 bytes).
- Starvation by one user: 20 bombs 0.1 s apart, each hung up after 0.5 s: 13 `429`, 7 hung up; the other user's 8 uploads `201` in 0.17 to 0.24 s. 100 bombs 0.02 s apart: 92 `429`, 8 hung up; other user 0.17 to 0.22 s. Readers of hung-up requests lived at most 0.57 s; at most 2 readers alive; no zombie; none left. Through nginx 1.27 with the shipped proxy settings: the same, readers lived at most 0.45 s.
- Leak check: 40 hang-ups mixed between waiting (0.3 s) and running (0.6 to 1.5 s), then the same user's 6 uploads on fresh connections: 6 `201`.
- Same user via both API processes: one account with 6 parallel bomb loops for 26 s held one slot in each process (6 bombs stored); a second user meanwhile 37 of 37 `201`, max 0.27 s.
- Several accounts (T-A3-11, open): 2 accounts x 3 loops: a third user's upload `503` 15 of 18 times; 4 accounts x 2 loops: 17 of 17, and 12 of 13 in a second run. `503` arrives after 1.01 to 1.04 s. During the attack `/health` max 34 ms and pasted-text uploads `201` in at most 41 ms.
- Legitimate load: 3 users uploading the 100-page PDF at once: 3 `201` (4.1 to 4.3 s); 4 users: 3 `201`, 1 `503`; 6 users: 4 `201`, 2 `503`.
- Child environment (T-A3-8): the API was started with canary `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `HF_TOKEN`, `AWS_SECRET_ACCESS_KEY`, the real `DATABASE_URL`, and `PYTHONPATH`/`PYTHONSTARTUP`/`PYTHONUSERBASE` pointing at a directory with a `sitecustomize.py`, `usercustomize.py` and startup file that log their PID. `/proc/<pid>/environ` of every live reader: only `PATH`, `LANG=C.UTF-8`, `PYTHONDONTWRITEBYTECODE`. cwd: an empty `0700` `/tmp/pdf-reader-*` directory. The canary ran in the uvicorn supervisor, its resource tracker and both workers, and in no reader; `worker_command()` with those variables passed explicitly and cwd in the canary directory did not run it either.
- Output cap (T-A3-9): cap 24,065,536 bytes. 200 MB written fast: `422` in 0.05 s; 200 MB without a newline: 0.14 s; 30 MB trickled: `422` at the cap in 1.16 s; parent peak RSS +25 MB per case. 200 MB on stderr: discarded, result read.
- Memory (T-A3-10): `oom_score_adj` 1000 in every sampled reader. Reader `VmPeak` 101 to 115 MB (100-page text `201` in 3.1 s, 300-page image PDF `201` in 1.2 s, 200 MB bomb `201` in 11.9 s); memory bomb `VmPeak` 169 MB, `VmHWM` 121 MB, `422` in 0.34 s. The budget test fails when `WEB_CONCURRENCY:-3`, `mem_limit: 1g` or `3g`, `PDF_EXTRACT_MEMORY_MB` 230 or `PDF_EXTRACT_MAX_PARALLEL` 3 is set. uvicorn's supervisor (28 MB) and resource tracker (16 MB) are not in the formula (T-A3-13, open).
- Orphan: API worker `SIGKILL`ed during a bomb parse: the reader finished and exited 12 s later; uvicorn started a new worker.
- NUL (T-B2-6): every text field tried is `422` (or stripped for the filename, `404` for a case path); no `500`, no traceback, marker text not in the log. Details in `docs/REQUIREMENTS.md`.
- Client IP (T-A3-12, open): through nginx 1.27 with the shipped proxy settings and uvicorn `--forwarded-allow-ips='*'`, 8 registrations without `X-Forwarded-For`: 5 `201`, 3 `429`; 8 with a forged header each: 8 `201`.

Not tested: a real 2 GB container with the backend image (the `ghcr.io` uv base image cannot be pulled here), so the OOM order under real cgroup pressure was not observed in this round.
