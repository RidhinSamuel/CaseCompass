# B1 retest: query cache and shared limits (T-B1-1 to T-B1-9)

Branch `retest/B1` from `ticket/B1-redis` at `3ab6903`, 2026-12-20. Every number here comes from a
run on this machine. Defect rows are in `docs/REQUIREMENTS.md` (T-B1-1 to T-B1-11).

## Gate (before testing)

- Every fix is in the code: `users.docs_version` + migration `0006` + `services/docs_version.py`
  bumped in `_persist` (create and upload), `delete_document` (both paths), `_requeue_failed`,
  `_reset_undecodable` and the worker's `_write_chunks`, each in the same transaction; the search
  reads it from the user row; `question_guard.py`; `RedisDataError`; per-user `qcm:{user}` with a
  30 day TTL; per-entry `at`; `QUERY_CACHE_BUDGET_MS`; smoke `no_redis` fixture; `/api/system/cache`
  per caller.
- `tests/unit/test_b1_tester.py` against `origin/test/B1`: the 10 strict xfail markers are gone.
  Edited tests: the T-B1-2 unit tests now pass the version number to `begin` themselves, so at the
  unit level they only show "a different version is a different key" (weaker, but forced by the
  API change; the real check moved to functional tests, which pass and which this retest extends);
  the T-B1-3 and T-B1-5 tests switch semantic matching on (needed, since it is now off by default);
  T-B1-4 gained a third case. None asserts less about the behaviour the defect describes.
- Owner table: rows "Q1 Redis use" and "Q3 Redis optional?" are byte-identical to
  `origin/main-9v676o` (413 and 169 bytes). P11 to P14 exist and each says "awaiting the owner".

## Setup

Postgres 16 + pgvector (database `cc_b1_retest`, migrated), Redis 7.0.15 on port 6431
(`allkeys-lru`, 128 MB, no persistence, debug command on), RabbitMQ on 5692 and the real ingest
worker; uvicorn `--workers 2` on 18321 (default settings) and single-worker copies on 18330 to 18335
(Redis direct, behind `../B1-tester/delay_proxy.py` at +30, +60, +100, +250 ms, and no Redis), plus
18336 with `QUERY_CACHE_SEMANTIC_THRESHOLD=0.95` and `../B1-tester/echo_llm.py`. Real MiniLM embedder
and re-ranker. LLM stand-in `quote_llm.py` (answers with the start of passage [1]; its delay is read
from a file, so it can be made slow mid-test). Vite dev server on 5189, Playwright Chromium.
Rate limits raised (10 000 per minute) so they never block, but they still call Redis.

## Suites (branch with the retest's tests)

| Suite | Result |
|---|---|
| ruff `app tests eval` | clean |
| smoke | 4 pass without `REDIS_URL`, 4 pass with it |
| unit | 676 pass, 17 strict xfail (T-A3-14, and 16 new: T-B1-10 x14, T-B1-6, T-B1-11); coverage 93 % |
| security | 43 pass |
| functional (real Postgres + Redis) | 138 pass (24 new in `test_b1_retest_db.py`), 4 strict xfail (older open defects) |

## Verdicts

| Defect | Verdict | Evidence |
|---|---|---|
| T-B1-1 | Verified (default off) | threshold 1.0 in config, `.env.example`, README; compose does not set it; the API reports 1.0 and a reworded question is a miss (`api_default_threshold.txt`). The guard itself: new T-B1-10 |
| T-B1-2 | Verified | 24 functional tests; `api_race.txt` (6 of 6 rounds, 2 workers, search in flight during the delete: no stale answer); browser screenshots 01 to 06; `migration_check.txt` |
| T-B1-3 | Verified | functional: TTL 2 s, an expired semantic entry is not served while newer ones keep the list alive |
| T-B1-4 | Verified | functional: 5 kinds of poisoned value, each a miss, breaker closed, healed by the next store |
| T-B1-5 | Verified | functional: every key has a TTL; counters 25 to 30 days |
| T-B1-6 | Reopened (partly fixed) | `latency_slow_redis.jsonl`, `latency_slow_redis_llm1500ms.jsonl`, `breaker_recovery.json`; unit strict xfail |
| T-B1-7 | Verified | smoke 4 of 4 with and without `REDIS_URL` |
| T-B1-8 | Verified | byte comparison above |
| T-B1-9 | Verified | functional: another user sees zeros; no cookie or a bad token: `401` |
| T-B1-10 (new, Medium) | Open | `guard_attack.txt` / `.json`, `api_semantic_guard.txt`; 14 unit strict xfail cases |
| T-B1-11 (new, Low) | Open | unit strict xfail; `latency_slow_redis.jsonl` (+100 ms: 4 of 145 searches reached Redis in 20 s) |

## Files

| File | What it shows |
|---|---|
| `guard_attack.py`, `guard_attack.txt`, `guard_attack.json` | 54 new different-answer pairs and 25 paraphrases, real MiniLM cosines, guard verdicts. Wrong reuse with the guard: 28 / 26 / 25 / 20 / 5 of 54 at 0.85 / 0.90 / 0.95 / 0.97 / 0.99 (cosine alone: 48 / 43 / 34 / 29 / 11). Paraphrases reused with the guard: 10 / 10 / 9 / 6 / 2 of 25. The guard alone passes 30 of 54 wrong pairs and 10 of 25 paraphrases. The pairs were written to target its stop-word list, so this is an attack rate |
| `api_semantic_guard.py`, `api_semantic_guard.txt` | API at 0.95: 8 of 8 wrong pairs served as `semantic-hit` with the first question's answer |
| `api_default_threshold.txt` | API at the default: the reworded question is a `miss` |
| `api_race.py`, `api_race.txt` | 2 uvicorn workers; the LLM waits 2 s; the delete commits while the search waits; the next 3 searches never contain the deleted text (6 rounds) |
| `latency_slow_redis.py`, `latency_slow_redis.jsonl` | median ms first / second ask: no Redis 116 / 118; +0 113 / 5.2; +30 273 / 101; +60 424 / 192; +100 116 / 118 (bypass; probe every 5.8 s at 627 ms); +250 127 / 128 |
| `latency_slow_redis_llm1500ms.jsonl` | same with a 1.5 s LLM, 8 questions: no Redis 1619 / 1618; +0 1611 / 5.7; +30 1772 / 100; +60 1923 / 191 |
| `breaker_recovery.py`, `breaker_recovery.json` | `DEBUG SLEEP 0.6`: one search 376 ms, `bypass` for 5.06 s, then hits |
| `migration_check.py`, `migration_check.txt` | 200 000 users, 2 000 documents: upgrade 0.65 s (with uv start-up), no rewrite, values 0, NOT NULL, default 0, downgrade and re-upgrade keep every row, one head; behind an open transaction that read `users` the ALTER waits and new reads of `users` queue behind it |
| `browser_delete_check.js`, `browser-delete-check.json`, `01` to `06` JPEGs | upload the sample PDF and a marked note, ask twice (miss, hit, note quoted), delete the note, ask twice (miss, hit): the marked text is not on the page |
| `quote_llm.py` | the LLM stand-in |

Round trips per search (Redis `MONITOR`, default settings): a miss is `EVALSHA` (search per minute),
`EVALSHA` (search per day), `GET` (lookup), `EVALSHA` (LLM cap), `SET` (store), then after the
response `HINCRBY` + `EXPIRE` (counters); a hit is two `EVALSHA` and the `GET`, then the counters.

## Not tested

- Docker Compose itself (the stack ran as local processes); Redis with a password or TLS.
- A real LLM (stand-ins only); real network latency between hosts (the proxy adds a fixed delay).
- The migration under real production traffic; only the lock queue was shown, not its duration
  under load.
- Semantic matching with a threshold other than 0.95 through the API (the guard script covers
  0.85 to 0.99 offline).
