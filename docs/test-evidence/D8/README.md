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
