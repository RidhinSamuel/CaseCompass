# R3: independent retest of D8 (PDF fair share), D9 (production compose) and D11 (U1/R2 fixes)

Independent tester (not the developer), 2026-12-22, branch `retest/R3` from `main-9v676o` at `cc7676a`. No application code
was changed. Verdicts per row are in `docs/REQUIREMENTS.md` (text starting `R3:`); new defects are T-R3-1 to T-R3-7 there, with
strict xfail tests in `backend/tests/unit/test_r3_tester.py` and `frontend/tests/R3.tester.test.tsx` (`it.fails`).

Setup: own database (`case_r3`, `case_r3_test`), own Redis on port 16393 (db 3, 4, 6, 7) with three latency proxies
(`scripts/delay_proxy.py` of D8-tester: 60 +- 30 ms, 100 +- 95 ms, 130 ms per direction), real uvicorn with 2 workers at
defaults (Python 3.11, Postgres 16 + pgvector), every client on its own `127.x.y.z` address, the tester's harness
`D8-tester/scripts/td8.py` (copy in `scripts/` with one new option `--attack-file`). The box had 4 cores and was shared
with other agents; the first D8 series (pile, big, ips, mp) ran while my 260-run test loops were also running (load average 3 to 5),
the "quiet" series after them (`res_q*.jsonl`). Absolute latencies are noisy. The RabbitMQ worker was not started for the
load runs. Note: the API of my load runs published its ingest messages to the shared default queue `case_compass.ingest`
(nobody consumes it; 5,700 messages were already in it), and one `python -m app.workers.requeue` run added 30 more (a mistake:
I forgot to set `RABBITMQ_INGEST_QUEUE`; later runs used `cc.r3.ingest`).

## Verdicts

| Row | Verdict | Evidence |
|---|---|---|
| T-D8-1 limiter race | **Verified** | `results/limiter_after.txt`: exactly 6 in 60 of 60 rounds (direct, 60 +- 30 ms, 100 +- 95 ms). `results/flake.txt`: the global LLM cap test 65 of 65 in each of 4 settings (direct, 60 ms, 100 +- 95 ms, no Redis) = 260 of 260. `results/limiter_probe.txt`: refund of a refused Redis-recorded hit leaves at most `limit` members, no double decrement, `hit_all` consistent. |
| T-D8-2 pile-up | **Verified** | `results/summary_pile.txt`: 70 and 100 addresses, login max 1.0 to 1.4 s (was 15.7 s), document list max 0.06 to 0.37 s (was up to 14.9 s), no `500`, DB connections 23 to 40 (was 61). `rollback()` regression: `scripts/rollback_probe.py` (stored fields correct after a reader wait) and the UI upload screenshot. Eviction rule: `results/evict_probe.txt` (T-R3-7 e). |
| T-D8-3 100-page honest PDF | **Verified on an idle box, with limits** | Quiet: 8 addresses 9.7, 9.5, 9.3 s; 16: 16.5, 17.1, 15.9 s; 32: 18.4, 29.3, 24.1 s (`results/summary_big.txt`, `res_qbig.jsonl`). Loaded box: 32 addresses never in 150 s once, 58.5 s at 8 once. Hostile many-page file defeats the grace: T-R3-6. |
| 1-page victim 3 / 16 / 32 | Verified | 23/23, 25/25, 25/25; 12/12, 13/13, 13/13 and 11/11, 12/12, 12/12; 5/6, 5/5, 7/8 (`results/summary_ips.txt`) |
| T-D8-4 documentation | **Verified** | numbers in README section 5 match the re-run |
| T-D8-5 documentation | **Verified** (kill -9 not repeated) | README section 5 |
| Hostile many-cheap-pages file (new) | **Defect T-R3-6 (Medium)** | victim 0/2, 2/2, 1/2, 0/2, 0/2 and 0/2, 0/2 (32 addresses) against 11 to 13 of 11 to 13 |
| T-D9-1 .. T-D9-10 | **Verified** (T-D9-3 by stub only; T-D9-10 (c) by reading) | `results/d9_redeploy_poll.txt`, README rows; T-R3-5 for the interrupt gap |
| T-R2-1 .. T-R2-5 | **Verified** (T-R2-5 for the reported pair only: T-R3-4) | `results/probe_guard.txt`, `scripts/probe_ac.py`, screenshot |
| T-U1-1 .. T-U1-7 | **Verified** with gaps T-R3-1, T-R3-2, T-R3-3 | `results/probe_path.txt`, `probe_redact.txt` |

## D8: what was run

- `scripts/flake_limiter.py` is the tester's (D8-tester); I ran it for 60 rounds against Redis directly, through the 60 +- 30 ms and the
  100 +- 95 ms proxy (`results/limiter_after.txt`). `scripts/limiter_probe.py` also counts the Redis sorted-set size after each storm and
  runs `hit_all` with limits 3 and 100 from 10 threads.
- `scripts/flake_loop.sh`: `tests/security/test_rate_limits.py::test_global_llm_cap_holds_under_parallel_burst_across_users` 65 times per setting.
- `scripts/runall.sh` (pile70/pile100, honest100 at 3, 8, 16, 32, 64 addresses, one-page victim at 3, 16, 32, many-page hostile) and
  `scripts/runquiet.sh` (honest100 at 8, 16, 32 x 3; one-page victim at 16 addresses with the single-page and the many-page hostile file x 3).
- `scripts/genpages.py` builds the many-pages hostile PDF (`python genpages.py out.pdf 400 0.5 text`): 400 page objects sharing one content
  stream that inflates to 0.5 MB; the reader child reports a page every 30 to 40 ms, the whole file takes 12 to 15 s.
- Result tables: `results/summary_*.txt`; raw one-line JSON runs: `results/res_*.jsonl`.

## D9: what was run

Real Docker (`dockerd --iptables=false --storage-driver=vfs`, started and stopped by pid). `ghcr.io` is blocked, so the backend image
was not built from the Dockerfile: the images that already existed in the local daemon (built for the D9 tester from the repo's Dockerfiles with the
documented workaround) were used, with the backend's `app/` and `alembic/` of this branch copied over (`FROM case-compass-backend:local`,
`COPY app`), and the frontend image `d9-frontend:local` (its nginx config is replaced by the mounted
`frontend/nginx.tls.conf.template`, so the image's own `nginx.conf` does not matter). The stack: `docker-compose.prod.yml` + `docker-compose.prod-ci.yml`
with `--no-build`, fake LLM, throwaway random secrets in a file outside the repo, self-signed certificate from `scripts/make_dev_cert.sh`.
Screenshots `D9-https-document-ready-after-restart.jpg` and `D9-https-search-result.jpg` come from the stack AFTER the daemon restart,
the worker scale-up and the backend recreation (`scripts/pw_d9.js`: register, paste, wait for `ready`, search, cookies `Secure` and `httpOnly`).

## D11: what was run

`scripts/probe_path.py` (28 path shapes through `user_path_hits`), `scripts/probe_redact.py` (34 redaction forms),
`scripts/probe_guard.py` (interrupted first `write_lock`, deleted `.head` / `.flock`), `scripts/probe_ac.py` (answer-check timing 5 KB to 220 KB and
more shapes), the `eval.run --out` guard by running the CLI, whitespace paste through the API and the UI (`scripts/pw_ws.js`), CORS header check, requeue shutdown log,
the two eval mutants. Case-filter labels: `scripts/pw_case.js` (Chromium 320 x 700 against Vite with the real API).

## Screenshots

| File | What was clicked | Result |
|---|---|---|
| `T-R2-5-search-320-case-filter.jpg` | register, create four documents with long case ids, open Search at 320 px | the reported pair has different labels, no horizontal scroll; the two ids that differ in the middle show the same label (T-R3-4) |
| `T-U1-6-ui-whitespace-paste-rejected.jpg` | Documents, Paste text, text of spaces and tabs, submit | red message "Upload failed: Value error, raw_text must contain text, not only whitespace" |
| `D8-ui-pdf-upload-after-rollback.jpg` | Documents, Upload PDF, the 100-page honest PDF | document listed (after `db.rollback()` in the route) |
| `D9-https-document-ready-after-restart.jpg` | register over `https://localhost`, paste text, wait | badge `ready` (worker back after the daemon restart) |
| `D9-https-search-result.jpg` | Search "What interest rate applies to the delay?" | answer with citations (fake LLM) |

## What I could not verify

Let's Encrypt issuance and renewal (stub `docker` only); the certbot service's own healthcheck schedule; a real 2 GB container limit; the
worker consuming zero-width text (schema and chunker only); `kill -9` of an API worker (D8-tester's run not repeated);
the 276 of 276 RAGAS comparisons; the CI flake itself (not reproduced before or after the fix).
