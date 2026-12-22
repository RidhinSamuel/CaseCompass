# D8-tester: independent test of T-A3-14 (global fair share of the PDF reader)

Independent tester (not the developer). No UI is touched by D8, so there are no screenshots; the evidence is load
runs against real services: real `uvicorn app.main:app --workers 2` (Python 3.11, every setting at its default, including
`PDF_EXTRACT_QUANTUM_SECONDS=1` and `PDF_EXTRACT_QUEUE_WAIT_SECONDS=15`), Postgres 16 + pgvector
(own database `case_td8`), Redis (own db 7, flushed before each series), the 610,929-byte hostile file of D8/A3d
(one page whose Flate stream inflates to 200 MB; 10 to 20 s to read on this shared 4-core box), a one-page PDF
and a 100-page honest PDF (`honest100.pdf`, 155,397 bytes, 547,426 characters, reads in 3.2 s alone). Every
client binds its own `127.x.y.z` source address, every run its own address block. The box was shared with other
agents and with my own background jobs, so absolute latencies are noisy. The RabbitMQ ingest worker was not
started (uploads answer `201` without it; the parse and fair share are in the API process).

Scripts: `scripts/td8.py` (harness), `scripts/run_series.sh` (3 runs per scenario), `scripts/serve.sh`,
`scripts/summarize.py`, `scripts/kill9.py` + `run_kill9.sh`, `scripts/run_nginx_spoof.sh` + `nginx-reduced.conf`,
`scripts/delay_proxy.py`, `scripts/flake_loop.sh`, `scripts/flake_limiter.py`, scenario files `scripts/scen_*.txt`.
Raw output: `results/*.jsonl` (one JSON per run), `results/summary.txt`, `results/flake*.txt`, `results/kill9.txt`,
`results/nginx_spoof.txt`.

## Verdicts

| Question | Verdict |
|---|---|
| Does the D8 fair share keep a one-page-PDF victim served with 3, 8, 16 attackers? | Yes, with and without Redis: `201` rate 1.00 in every run (table 1). |
| 24 and 32 attacker addresses (new) | Degrades: 24: 0.88 to 1.00; 32 with Redis: 0.75 in all three runs (the first upload of the victim waits the 15 s queue limit and gets `503`), without Redis 0.50 to 1.00. The victim's throughput falls from 20 uploads per 30 s (3 attackers) to 3 to 6 (24 to 32) and the median `201` latency from 0.9 s to 3 s (T-D8-4). |
| Attackers that rotate accounts per turn | Held: 1.00 with 8 addresses, 0.90 to 1.00 with 24 (churn). |
| Many tiny valid PDFs | Held: 1.00 at 16 and 32 addresses, latency 0.34 s and 1.3 s. |
| Slowloris body (100 sockets, 10 addresses) | No effect: it holds no slot and no DB connection (the body is read before the route runs); `/health` max 0.09 s. |
| Attackers that cancel (hang up after 2 s) | Held: 1.00, no reader or zombie left, 400+ hang-ups per run. |
| Two honest users at once | Fine: alone 28/28 each at 0.17 s; with 8 attackers 17 to 18 of 17 to 18 each. |
| 100-page honest PDF | **Starved** with 16, 32, 64 addresses and 16 addresses with a fresh account per turn: no `201` in 150 s of retries (T-D8-3); served after 11 s (3 addresses) and 29 s (8). D4 code served it after 21, 33 and 59 s for 3, 8, 16: D8 regressed for big files. |
| 503 retry behaviour | The UI does not retry: it shows the `detail` text and the user must press Upload again (file stays selected); `Retry-After: 5` is sent but not read by the UI. A client that retries every 5 s succeeds when the flood is small (above) and never when it is large. |
| kill -9 of an API worker mid-parse | No slot or usage leak: slots die with the process, the supervisor starts a new worker after about 5 s, the six users then upload at once. The reader child of the killed worker is orphaned and runs on (here about 8 s more; bounded by the 30 s box and the CPU limit of 32 s) (T-D8-5, Info). |
| X-Forwarded-For / X-Real-IP spoofing | Not possible: from an untrusted peer uvicorn ignores them (8 addresses, random headers: 1.00, attackers got `429`); through an nginx with the shipped `proxy_set_header` lines the same (1.00, `429` 84 and 91). |
| Memory and time bounds of the 15 s queue | `/health` stays at 0.6 s at most; threads 94 and RSS 490 MB at 100 waiting addresses (8 attackers: 49 threads, 423 MB). **But each waiting upload holds a pooled DB connection**: with 70 to 100 addresses the pool of 30 per worker is full, login and the document list stall for about 15 s and uploads get `500` after 30 s (T-D8-2). |
| `test_global_llm_cap_holds_under_parallel_burst_across_users` flake | Real race in `SlidingWindowLimiter`, not a test artefact (T-D8-1). The pytest test itself passed 160 of 160 times (40 each with direct Redis and with 60, 130 and 100 +- 95 ms of added Redis latency); the limiter alone, 50 hits from 10 threads against limit 6, let 7 to 11 through in 46 of 60 rounds with 100 +- 95 ms latency and exactly 6 in 200 of 200 rounds with direct Redis. |

## 1. Victim success with N attacker addresses (30 s runs, 2 loops per address, hostile file)

Victim: one-page PDF every 0.5 s after each answer, own address. `201` of attempts per run; the third column is
the median of the three rates. Source: `results/ips_redis.jsonl`, `results/ips_noredis.jsonl`, `results/summary.txt`.

| Addresses | With Redis | rate median (range) | median `201` latency | slowest answer | Without Redis | rate median (range) |
|---|---|---|---|---|---|---|
| 3 | 20/20, 20/20, 24/24 | 1.00 | 0.93 s | 1.6 s | 19/19, 22/22, 23/23 | 1.00 |
| 8 | 14/14, 16/16, 16/16 | 1.00 | 0.93 s | 7.2 s | 17/17, 19/19, 17/17 | 1.00 |
| 16 | 6/6, 10/10, 9/9 | 1.00 | 0.91 s | 15.5 s | 7/7, 8/8, 12/12 | 1.00 |
| 24 | 7/8, 5/5, 6/6 | 1.00 (0.88 to 1.00) | 1.16 s | 15.2 s | 7/8, 8/8, 6/6 | 1.00 (0.88 to 1.00) |
| 32 | 3/4, 3/4, 3/4 | 0.75 (all three) | 2.98 s | 15.3 s | 1/2, 2/2, 2/2 | 1.00 (0.50 to 1.00) |

The rate hides the cost: the victim's attempts per 30 s fall from 20 (3 addresses) to 6 to 10 (16), 5 to 8 (24) and
2 to 4 (32), because it queues behind the others for its share (that is the fair share working, but a user with a
five-second upload gap becomes a user with a ten-second one). The README's "median `201` latency 0.7 s ... however
many addresses" holds up to 8 addresses here (0.9 s on this loaded box) and not at 24 or 32.

Other scenarios (with Redis, 2 runs each unless noted, `results/other_redis.jsonl`):

| Scenario | victim `201` of attempts | notes |
|---|---|---|
| churn8: 8 addresses x 2 loops, a fresh account per turn | 19/19, 18/18 | slowest 7.2 s |
| churn24: 24 addresses, 6 accounts each | 9/10, 8/8 | the `503` is the first upload (15 s) |
| tiny16: 16 addresses sending one-page PDFs back to back | 32/32, 33/33 | attackers 567 and 600 `201`, victim median 0.34 s |
| tiny32 | 15/15, 16/16 | median 1.3 s |
| cancel16: hang up 2 s after sending | 22/22, 21/21 | 419 and 406 hang-ups, readers left 0, zombies 0 |
| xff8: random X-Forwarded-For + X-Real-IP, untrusted peer | 20/20, 20/20 | attackers still got `429` |
| two8: two honest users with 8 attackers | 18/18 and 17/17; 17/17 and 18/18 | |
| two0: two honest users, no attack | 28/28 and 28/28 each | median 0.17 s |
| slow8: 100 slowloris uploads + 8 hostile addresses | 18/18, 18/18 | `/health` max 0.09 s, login max 0.63 s, threads 49, 26 DB connections |
| nginx + random XFF (`results/nginx_spoof.txt`) | 19/19, 19/19 | attackers `429` 84 and 91 |

## 2. Honest 100-page PDF (T-D8-3)

Victim uploads `honest100.pdf` (alone: `201` after 3.2 s), on `503` waits `Retry-After` (5 s) and tries again, for at
most 150 s. Attackers: hostile file, 2 loops per address. `results/big_redis.jsonl`, `big2_redis.jsonl`, `big_d4.jsonl`.

| Attackers | D8 (this code) | D4 code (commit 1426483, before D8) |
|---|---|---|
| none | `201` after 3.2 s | not run |
| 3 addresses | `201` after 10.8 s (2 tries) | `201` after 21.4 s (4 tries) |
| 8 addresses | `201` after 29.2 s (4 tries) | `201` after 33.4 s (6 tries) |
| 16 addresses | **never**: 17 tries in 150 s, all `503` (3 of them after the full 15 s wait) | `201` after 58.9 s (10 tries) |
| 32 addresses | **never**: 10 tries, all `503` | not run |
| 64 addresses | **never**: 9 tries, all `503` (first one after 28.5 s) | not run |
| 16 addresses, fresh account per turn | **never**: 17 tries, all `503` | not run |

One run per cell (the 150 s runs are long). Reason (code): the file needs more than one quantum, so in the express
lane it is stopped after 1 s whenever a waiter with less usage is queued; the stopped run is charged to its owner
(usage up), so the retry ranks even lower; the general slot is held by the flooders' 10 to 20 s parses, which no
quantum interrupts. The README says "an honest user is delayed, not refused" and that "a PDF that needs more than
one quantum under contention can only use the general slots"; the second sentence is true, the first is not for
such a file. A scaled unit reproduction (1/4 time scale, 16 addresses, 20 s) is the strict xfail
`tests/unit/test_d8_tester.py::test_an_honest_file_longer_than_one_quantum_eventually_gets_read_under_a_flood`.

## 3. 15 s queue wait: how many waiters, what does it cost (T-D8-2)

Waiters are limited by one per account and one per address per API process, so an attacker needs addresses AND
accounts (registration allows 5 per minute per address; one account per address is enough). `--n N --loops 1 --monitor`:
N addresses each keep one hostile upload in flight; a separate address samples `/health`, a login and `GET /api/documents`
every 2 s. Source: `results/pile_redis.jsonl` (first run, before the list probe existed), `pile2_redis.jsonl`, `pile_wait1.jsonl`.

| Run | `/health` max | login max | document list max (median) | DB connections max | threads / RSS | attacker answers |
|---|---|---|---|---|---|---|
| 40 addresses x2 | 0.16, 0.06 s | 0.65, 4.31 s | not probed | 50, 52 | 70, 69 / 416, 424 MB | `503`, `201` |
| 70 addresses x2 | 0.34, 0.08 s | 15.7, 15.8 s | 2.6 (0.02), 7.5 (0.58) s | 61, 61 | 61, 71 / 471, 474 MB | `503`, `201` |
| 100 addresses x2 | 0.57, 0.08 s | 15.7, 5.2 s | 14.9 (14.7), 3.9 (0.02) s | 61, 61 | 84, 94 / 470, 490 MB | `503`, `201`, and `500` after 30 s (4 and 6; pool timeout) |
| 100 addresses, `PDF_EXTRACT_QUEUE_WAIT_SECONDS=1` (control, same code) | 0.45, 0.34 s | 3.2, 4.2 s | 2.1 (1.4), 0.7 (0.03) s | 61, 61 | 127, 138 / 494, 523 MB | `503` |

Server log: `QueuePool limit of size 10 overflow 20 reached, connection timed out, timeout 30.00`. Cause: the route
depends on `get_current_user` and `get_db`; the first query opens a transaction and the connection stays checked out
until the response is sent, so every queued upload holds one for the whole queue wait (and parse). With the old 1 s
wait the same 100 addresses also fill the pool (61 connections) but the stalls are 3 to 4 s instead of 15 s and nothing
fails with `500`. `tests/functional/test_d8_tester_db.py` checks the pool during the reader call (strict xfail).

## 4. Flake `test_global_llm_cap_holds_under_parallel_burst_across_users` (T-D8-1)

Method: `scripts/flake_loop.sh` runs the test 40 times in a row against a real Redis (db 8, own Postgres database
`case_td8_test`, `RUN_FUNCTIONAL_TESTS=1`, dummy provider key), directly and through `scripts/delay_proxy.py`
(per-direction latency; the app's Redis timeout is 0.25 s). `scripts/flake_limiter.py` isolates the limiter: 10
threads, 50 hits, `SlidingWindowLimiter(6, 60, name=...)`, the real `redis_gate`.

| Redis latency | pytest test, 40 runs | limiter alone: allowed hits per round (limit 6) |
|---|---|---|
| none | 40 pass | 6 in 200 of 200 rounds |
| 60 +- 30 ms | 40 pass | 6 in 40 of 40 rounds |
| 130 +- 40 ms | 40 pass | not run |
| 100 +- 95 ms (timeouts, breaker flaps) | 40 pass | 6: 14, 7: 22, 8: 14, 9: 6, 10: 2, 11: 2 (of 60 rounds) |

Cause (`app/core/rate_limit.py`, `SlidingWindowLimiter._shared` / `hit`): the hits this process counted in memory
(`_local_active`) are read BEFORE the Redis round trip and Redis never sees hits counted in memory while the
breaker was open. A thread whose Redis call is slow (late, but not timed out) works from a stale "mine = 0", and
Redis, which holds none of the in-memory hits, allows it. Redis lets at most `limit` hits through and the memory
count at most `limit`; together up to the number of threads in flight more. The D4 change (the LLM cap call is
exempt from the per-request Redis budget, `redis_time_budget(0)`) does not cause it, but removes the budget that
used to skip such calls. Deterministic reproduction without Redis latency: `tests/unit/test_d8_tester.py::
test_in_flight_redis_call_cannot_push_the_limiter_over_its_limit` (strict xfail, 3 hits for a limit of 2). I could
not reproduce the pytest failure itself in 160 runs, so I cannot prove this is the CI run's cause; it is the only
mechanism I found that gives exactly this symptom (8 > 6), and with Redis latency near the 0.25 s timeout it is
frequent. Related: T-D7-8 (overshoot after an outage) is a different case.

## 5. kill -9 of an API worker during parses (`results/kill9.txt`)

Six accounts on six addresses upload the hostile file; after 4 s one uvicorn worker (the one with a reader
child) gets `SIGKILL`. Results: the supervisor starts a replacement worker within 6 s; the killed worker's client got
`RemoteProtocolError`; the other clients got `201` (12.7 s) and `503`s; the orphaned reader (parent pid 1) kept
running and was gone between 6 and 12 s after the kill ; no zombie; afterwards all six users
upload a one-page PDF with `201` at once (0.15 to 0.21 s): no slot, per-user or per-IP count leaked (they are in the
dead process); Redis usage keys have a TTL (31 s left at the check) so the usage expires. The killed parse is never
charged (the `finally` does not run).

## 6. README claims against reality

| README claim | Checked | Result |
|---|---|---|
| Victim `201` rate 1.00 for 3, 6, 8, 16 addresses with Redis | table 1 | Confirmed (3, 8, 16). |
| Without Redis 0.83 (0.67 to 0.83) for 16 addresses | table 1 | Not reproduced: 1.00 in 3 runs here (their number is within noise). |
| Victim median `201` latency 0.7 s; slowest 15.1 s for 16 | table 1 | 0.9 s median on a busier box; slowest 15.5 s: confirmed within noise. |
| "an honest user is delayed, not refused" | section 2 | False for a file longer than one quantum (T-D8-3) and for the first upload at 32 addresses (`503` after 15 s). |
| "a client that keeps asking gets at least 1/(N+1) of the lane time" | tables 1, 2 | Consistent for one-page PDFs; a file longer than the quantum gets no lane time at all. |
| "Both answers carry `Retry-After: 5`" | route code + big runs | Confirmed (the harness read it). |
| Usage keys `cc:{env}:pdfr:u:` / `:i:`, hashed, 60 s window | Redis | Confirmed: 12 keys, TTL 31 s after a 60 s window. |
| `/health` stays responsive | pile runs | Confirmed (max 0.57 s). |
| "an upload rate limit in front of the parser was not needed" | tables | OK for one-page PDFs up to 24 addresses; see T-D8-2 and T-D8-4. |
| The UI shows the `503` text | `frontend/src/pages/Documents.tsx` (read, not clicked) | `Upload failed: <detail>`; no automatic retry. |

## Not verified

The shipped nginx and a 2 GB container (only a reduced nginx copy with the same `proxy_set_header` lines was used);
the RabbitMQ worker; IPv6; more than 100 addresses; Redis outage during a flood (unit tests only); a multi-host
deployment; whether the CI failure was this race (not reproduced at pytest level); the browser (no UI change).
Single runs only for the 150 s retry cells and the D4 comparison.
