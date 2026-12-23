# D8: global fair share of PDF reader time (defect T-A3-14)

No UI is touched, so there are no browser screenshots; the proof is a load test of the real API.

## Method

Same as `docs/test-evidence/A3d/` and `docs/test-evidence/D4/`: real `uvicorn app.main:app --workers 2` (Python 3.11, Postgres 16 + pgvector, defaults for every PDF setting except the two D8 values `PDF_EXTRACT_QUANTUM_SECONDS=1` and `PDF_EXTRACT_QUEUE_WAIT_SECONDS=15`), the 610,929-byte hostile PDF (one page whose Flate stream inflates to 200 MB; 10 to 17 s to read on this shared 4-core box, so the 8 s express box cuts it and the 30 s time box does not), a victim on its own address uploading a one-page PDF every 0.5 s after each answer, every client bound to its own `127.x.y.z` source address. Scenarios: `churn3` (3 addresses, a fresh account for every reader turn), `ips6`, `ips8`, `ips16` (N accounts on N addresses, 2 loops each). 3 independent 30 s runs per scenario, each run in its own address block (no shared counters, Redis flushed once per series). "before" = commit 1426483 (D4), "after" = this branch. The machine was shared with other agents' work, so absolute latencies are noisy.

## Results (victim `201` of attempts; rate median and range over 3 runs)

| Scenario | Before (D4, Redis) | After (D8, Redis) | After (D8, no Redis) |
|---|---|---|---|
| fresh account per turn, 3 IPs | 18/27, 23/29, 19/28: 0.68 (0.67 to 0.79) | 23/23, 24/24, 24/24: 1.00 | 23/23, 23/23, 24/24: 1.00 |
| 6 accounts, 6 IPs | 9/22, 4/19, 5/20: 0.25 (0.21 to 0.41) | 20/20, 22/22, 20/20: 1.00 | 20/20, 20/20, 19/19: 1.00 |
| 8 accounts, 8 IPs | 0/19, 6/20, 1/19: 0.05 (0.00 to 0.30) | 19/19, 18/18, 20/20: 1.00 | 12/12, 14/14, 18/18: 1.00 |
| 16 accounts, 16 IPs | 0/18, 0/18, 0/18: 0.00 | 12/12, 11/11, 11/11: 1.00 | 2/3, 5/6, 5/6: 0.83 (0.67 to 0.83) |

Victim `201` latency (median of the runs) was 0.7 s in every "after" scenario with Redis; the slowest answer (the first upload of a run, which meets all flooders at once) was 1.7, 4.7, 7.0 and 15.1 s for 3, 6, 8 and 16 attackers. The victim makes fewer attempts per 30 s than before (it waits for its turn instead of being refused). Without Redis one of three runs for 16 addresses was 0.67, below the 80% bar; with Redis every run of every scenario met it.

Single user, one-page PDF, 40 sequential uploads, three alternating before/after pairs (`results/idle_before_after.txt`): p50 0.44, 0.33, 0.21 s before and 0.36, 0.29, 0.22 s after: unchanged (a free slot adds no wait). The noise between pairs comes from the shared machine.

Tuning history: a first setting (quantum 2 s, queue wait 12 s) gave 16 addresses 0.75 to 1.00 and a victim latency of 1.7 s; quantum 1 s and wait 15 s (kept) gave 0.7 s (`results/tuning_*.txt`).

## Guarantee

Per API process and express slot: the waiting client with the lowest reader-time usage in the last 60 s gets the next turn (at most one quantum plus the reader start-up, about 0.4 s, after the lane holder is told to stop), and a client that keeps asking gets at least 1/(N+1) of the lane time against N others. Not covered: the general slots (a long legitimate PDF may hold one), and the first upload of a client that arrives together with N fresh flooders waits about N x (quantum + 0.4 s) / 2 lanes once (13.8 to 15.1 s measured for N = 16, against the 15 s queue limit; more addresses at once would give that first try `503`).

## Files

| File | Content |
|---|---|
| `results/before_redis.txt`, `results/after_redis.txt`, `results/after_noredis.txt` | One JSON line per run (victim codes, latencies, attacker codes, readers left after the run) |
| `results/summary.txt` | `scripts/summarize.py` over all result files |
| `results/idle_before_after.txt` | Single-user latency pairs |
| `results/tuning_*.txt` | Earlier settings, kept for honesty |
| `scripts/genhostile.py` | Builds the 610,929-byte hostile file and the one-page PDF |
| `scripts/fair8.py` | The load harness (scenarios, victim, idle latency) |
| `scripts/serve.sh`, `scripts/run_all.sh`, `scripts/summarize.py` | Start the API, run all scenarios 3 times, summarise |

## Not tested

The shipped nginx and a real 2 GB container (no image can be built here); IPv6 clients; more than 16 flooding addresses; Redis outage under load (covered by unit tests only); a multi-host deployment.

## Fix batch for the independent test (T-D8-1 to T-D8-5)

Same machine, same method, tester's harness (`docs/test-evidence/D8-tester/scripts/td8.py`, `run_series.sh`, `flake_limiter.py`). Redis on, every setting at its default (now including `PDF_EXTRACT_MAX_WAITING=32`).

| Defect | Change | Result (after) | Before (tester) |
|---|---|---|---|
| T-D8-1 limiter race | `SlidingWindowLimiter.hit`/`hit_all`: the final allow/refuse is taken under the lock, in one step with the in-process count, after the Redis answer; a hit Redis recorded but the process refuses is removed again | limit 6, 50 hits from 10 threads: exactly 6 in 100 of 100 rounds (direct) and 60 of 60 rounds (100 +- 95 ms per direction) (`results/t_d8_1_limiter_after.txt`) | 6 in 14 of 60 rounds with latency |
| T-D8-2 DB pool exhausted by waiting uploads | the route ends its transaction before it waits; at most 32 waiters per API process, the heaviest is pushed out with `503` | `results/after_pile.jsonl`, `after_pile.summary.txt`: login max 0.9 to 1.3 s, document list max 0.05 to 0.3 s, no `500`, 21 to 37 database connections (70 and 100 addresses, 2 runs each); with 100 addresses the one-page victim got `201` 1 of 15 and 1 of 3 (queue full of flooders), with 70 addresses 4 of 6 and 5 of 10 | login 15.7 s, list up to 14.9 s, `500` after 30 s, 61 connections |
| T-D8-3 honest 100-page PDF starved | reader child reports a `P` line per page; a parse that is reading pages keeps its express turn while at most 4 s ahead of the lightest waiter; a stuck parse (hostile file) gets none | time to `201` (2 runs each): none 3.3 s; 3 addresses 3.4, 3.5; 8: 9.2, 9.7; 16: 16.4, 16.5; 16 with account churn 16.5, 16.5; 32: 27.8 (2 tries), 18.3; 64: 17.4, 17.3 (`results/after_big.jsonl`) | never in 150 s at 16, 32, 64, churn16; 10.8 s (3), 29.2 s (8) |
| 1-page victim regression check | | 3 addresses 26/26, 25/25, 26/26; 16 addresses 13/13, 12/12, 13/13; 32 addresses 5/6, 3/4, 5/6 (0.83, range 0.75 to 0.83) (`results/after_ips.jsonl`, 30 s runs) | 20 to 24 / 6 to 10 / 3 to 4 uploads per run |
| T-D8-4 claims | README and requirements rows now state the working range and the cost | | |
| T-D8-5 orphan | documented in docs/architecture.md section 5 | | |

Tried and dropped: steering a preempted client to the general slots with an 8 s general quantum served the 100-page file only after 106 s at 16 addresses and 25 s at 3.

The unit run for the fix batch was done while the last `pile70` run was in progress, so its latencies carry a little extra load.

## Fix batch 2: the progress grace and many cheap pages (T-R3-6)

The R3 retest showed that the per-page progress grace of the fix batch above also protects a hostile file of 400 cheap pages (64 KB, 12 s to read), so 16 addresses sending it kept the express lane from a one-page upload. Fix: the reader child now writes `N <page count>` before the first `P` line, and the grace is granted only to a parse that is projected to be done inside `PDF_EXTRACT_EXPRESS_SECONDS` (`pdf_isolation._Progress.finishes_within`: pages still to read at the rate measured between the first and the latest page, added to the time already spent; fewer than 3 pages done, or an unknown page count, means no grace). The 400-page file projects to 12 s and gets none; the honest 100-page file projects to 2 to 3 s and keeps it.

Same machine and method (uvicorn 2 workers, Redis on, defaults, tester harness `docs/test-evidence/R3/scripts/td8.py` with `run_series.sh`; files built with `genpages.py 400 0.5 text` and a 100-page text PDF of 115,321 bytes that reads in 2.0 s alone). Load average during the runs 2.3 to 2.8 (other agents were using the box; this is NOT a quiet box, so absolute times are pessimistic).

| Scenario | Before (R3 retest) | After |
|---|---|---|
| One-page victim, 16 addresses x 2 loops sending the 400-page file, 30 s | `201` 0/2, 2/2, 1/2, 0/2, 0/2 | 12/12, 13/13, 12/12 (median 0.67 to 0.77 s) |
| Same, 32 addresses | 0/2, 0/2 | 7/8, 5/6, 7/8 (0.83 to 0.88) |
| Honest 100-page file, retry every 5 s, 3 addresses | 3.4 s, 3.5 s | 2.2, 3.3, 2.2 s (1 try each) |
| 8 addresses | 9.2, 9.7 s | 7.6, 8.1, 7.8 s |
| 16 addresses | 16.4, 16.5 s | 14.6, 15.6, 14.6 s |
| 32 addresses | 27.8, 18.3 s | 16.8, 17.0, 16.5 s |
| 64 addresses | 17.4, 17.3 s | 16.8, 16.0, 16.7 s |

Results: `results/r3fix_mp.jsonl`, `results/r3fix_big.jsonl` (scenario files `r3fix_scen_*.txt`). The single-page hostile file is unchanged by this fix (it never reported a page, so it never had grace); that scenario was not re-run. A first series run with the page-count line matched only at the very start of the output (the library can print a notice before it) gave the honest file no grace at all (8 s to 33 s at 8 addresses); the match was fixed and the series repeated; only the repeated series is recorded.

Limit: a file that is projected to finish just inside the 8 s box still gets up to 4 s of grace per turn.

## Fix batch 3: pacing the progress grace (T-R4-6, T-R4-7)

The R4 retest showed that the projected-finish rule of batch 2 measured the page rate from the FIRST page, so a file that starts with cheap pages and then slows down (3 cheap pages, then 3 x 1.7 s) was projected to finish and kept the lane. New rule (`pdf_isolation._Progress.finishes_within`, evaluated at every 0.25 s check): the page count is known and at least 3 pages are done; the last page is not older than half a quantum (a stall drops the grace at once); and the time per page over the LAST 6 pages times the pages still to read, plus the time already spent, fits in the express box. A run that the grace kept in the lane against a waiter is charged `GRACE_WEIGHT` (2) times its time. Not done from the suggestion list: a per-client cap on grace seconds and a ban after one stop (an honest file preempted once under CPU contention would then never finish in that minute).

Same method as before (real uvicorn, 2 workers, Redis on, defaults, R4 `td8.py`, `run_series.sh`, `waitquiet.sh` gate at 35% busy; own database `case_td8`, Redis db 7). Files: `genhostile.py` (bomb), `genpages.py 400 0.5 text` (`many400`), `genseg.py` `v1` = `3x0.001,3x42`, `v3` = `200x0.001,6x20,194x0.001`, `v6` = `4x0.001,7x28`, and the 115,321-byte honest 100-page file. Box load: whole-box CPU busy 0 to 5% at every run start (gate), 1-minute load average 1.2 to 3.3 (other agents' processes between runs).

One-page victim, `201` of attempts, 3 runs of 30 s (`results/r4fix_victim.jsonl`):

| Attacker file | 16 addresses | 32 addresses |
|---|---|---|
| one-page bomb | 9/9, 7/7, 7/7 | 4/5, 3/4, 5/6 |
| `many400` | 10/11, 10/10, 10/10 | 5/5, 2/3, 4/4 |
| `v1` | 10/11, 10/10, 10/10 (median 0.74 to 0.88 s; R4 before: 5/6, 5/6) | 5/6, 4/4, 5/5 (R4 before: 0/2, 0/2) |
| `v3` | 10/10, 11/11, 9/9 | 6/6, 6/7, 5/6 |
| `v6` | 10/11, 10/10, 7/7 | 5/5, 3/4, 3/4 (R4 before: 0/2, 0/2) |

At 32 addresses the success rate is 0.67 to 1.00 per run (below 0.80 in 3 of 15 runs: `many400` 2/3, `v6` 3/4 twice) and the median latency of a served upload is 1 to 11 s, because the queue holds 32 waiters per process; at 16 addresses every run is 0.99 to 1.00. Honest 100-page file, retry every 5 s, time to `201` / tries (`results/r4fix_big.jsonl`, repeat of 32 and 64 in `results/r4fix_big_32_64_repeat.jsonl`, previous code d26a98d on the same box in `results/r4fix_big_32_64_previous_code_ab.jsonl`):

| Flood | Time to `201` |
|---|---|
| 3 addresses | 4.5, 3.9, 3.5 s |
| 8 | 9.4, 9.0, 7.8 s |
| 16 | 17.5, 17.0, 16.8 s |
| 32 | 86.9 s (5 tries), 17.1 s, 26.8 s (2 tries); repeat: 20.2+4.3, 20.2+8.9, 18.4 s |
| 64 | 31.2 s (2 tries), 18.2 s, 19.3 s (2 tries); repeat: 99.4 s (6 tries), 18.0 s, 5.0+12.3 s |
| 16 addresses flooding `v1` | 18.2, 16.5, 17.7 s (R4 before: 25.8, 24.3 s) |
| 16 addresses flooding `many400` | 18.1, 16.9, 16.3 s |

All were served inside the 150 s deadline, but at 32 and 64 addresses a first attempt often ends in a `503` after the 15 s queue wait (the file is then served on the retry). The previous code (batch 2) on the same box did the same in 2 of 6 runs (`503` after 15.1 s and 15.2 s, then `201`), and measured 16.5 to 17.0 s in all runs on the earlier day, so this is run-to-run variance at the queue limit, not shown to be caused by the new rule; I did not find its cause. T-R4-7 limits are documented in `docs/ai-ml-pipeline.md` and `docs/known-limitations.md`.
