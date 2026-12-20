# B1 independent tester: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed)

Branch `test/B1` (from `ticket/B1-redis` at `08531f4`), 2026-12-20. Every number here comes from a
run on this machine. Defects are T-B1-1 to T-B1-9 in `docs/REQUIREMENTS.md`.

## Setup

- Postgres 16 + pgvector (database `cc_b1_tester`, migrated), Redis 7.0.15 on port 6391 (no
  persistence, `allkeys-lru`, `maxmemory 64mb`, debug command enabled for `DEBUG SLEEP`),
  RabbitMQ on port 5682 and the real ingest worker (`python -m app.workers.ingest_worker`).
- API: `uvicorn app.main:app --workers 2` on port 18091; single-worker copies on 18093 (same
  Redis), 18094 (no Redis) and 18095 (Redis behind `delay_proxy.py`, +100 ms per reply).
- Real MiniLM embedder and real cross-encoder re-ranker. The LLM is `echo_llm.py`: an
  OpenAI-compatible stand-in whose answer repeats the question it was asked, so an answer
  served for another question is visible.
- Frontend: Vite dev server (port 5179) proxying to the 2-worker API; Playwright Chromium.

## Suites (branch as delivered, before the tester's tests)

| Suite | Result |
|---|---|
| ruff (app, tests, eval) | clean |
| smoke | 4 pass without `REDIS_URL`; 3 pass, 1 fail with `REDIS_URL` set (T-B1-7) |
| unit | 560 pass, 3 xfail; coverage 93 % (`cache.py` 96 %, `redis_client.py` 98 %, `rate_limit.py` 99 %) |
| security | 43 pass |
| functional (real Postgres + Redis) | 104 pass, 4 xfail |
| tester tests `tests/unit/test_b1_tester.py` | 10 xfail (strict): each fails for the defect it names |

## Latency (median / p95 in ms, 8 questions each, HTTP round trip on loopback; `latency.jsonl`)

| Setup | Miss | Exact hit | Semantic hit |
|---|---|---|---|
| Redis up, 2 workers | 129 / 135 | 6.6 / 7.1 | 11.8 / 29.8 |
| No Redis (`REDIS_URL` empty) | 122 / 900 (p95 = first request, model warm-up) | 119 / 135 (no cache: full search) | 121 / 132 (full search) |
| Redis frozen (`SIGSTOP`: accepts, never answers), 2 workers | 139 / 148 (`bypass`) | 138 / 153 (`bypass`) | 136 / 160 (`bypass`) |
| Redis +100 ms per reply (still inside the 0.25 s timeout) | 1036 / 1998 | 517 / 518 | 627 / 631 |

In the browser (click to response, `browser-searches.json`): miss 316 ms, identical repeat 67 ms,
reworded 51 ms, Redis frozen 434 ms. A slow Redis is never cut off: about 9 Redis round trips per
miss and 5 per hit (T-B1-6). The developer's 459 ms miss was measured on a larger corpus; the
misses here are a single 1-page judgment.

## Findings by file

| File | What it shows |
|---|---|
| `semantic_pairs.py`, `semantic-pairs.json` | 40 question pairs that need different answers, real embedder: at 0.95, 9 of 40 reuse the other answer (T-B1-1); 0.99 still 2 of 40, keeping 1 of 10 paraphrases |
| `api_isolation_and_semantic.py`, `api-isolation-and-semantic.txt` | Same question and case for two users: miss for the second user; other case, no case, other `top_k`: miss; upper case and spaces: hit with the same answer and hits. 6 of 6 negation / party / number pairs come back as `semantic-hit` with the first question's answer |
| `api_staleness.py`, `api-staleness.txt` | A document pending during the search: never cached (twice a miss); after ingestion miss then hit with the new text; delete: miss, text gone. A delete while Redis is `SIGSTOP`ed returned `204` in 262 ms; the queued bump ran when Redis resumed, so that is not a lost bump |
| `api_lost_bump.py`, `api-lost-bump.txt` | A 1 s Redis stall opens the breaker; a delete in the next 5 s does not invalidate; afterwards the deleted text is a `hit` 3 times (T-B1-2) |
| `api_full_memory.py`, `api-full-memory.txt` | `allkeys-lru` when full: keys evicted (74), cache keeps working. `noeviction` when full: the delete's bump fails with OOM, reads still work, deleted text served as a `hit` (T-B1-2) |
| `api_poison.py`, `api-poison.txt` | Values written straight into Redis: forged `user_id`, bad JSON, wrong shape, 2 MB, wrong field types, future version: all rejected (never a 500, never another user's data; the legitimate semantic entry answered instead). A valid-shape value with `<img onerror>` is served as text (React escapes it). Wrong key types and a 500-char version token give `200` but open the breaker (`bypass`, T-B1-4) |
| `api_never_cache.py`, `api-never-cache.txt` | LLM down: `503` twice, nothing cached, first success afterwards is a miss; "could not find" answers: miss every time |
| `api_rate_limits.py`, `api-rate-limits.txt` | 9 failed logins for one email from 9 IPs, new TCP connection each (both workers): 5 × `401` then `429`. Hostile emails (CRLF, 100 kB, RTL/zero-width/emoji, glob characters, a Redis key pattern, invalid UTF-8 with NUL): all `401`, no key name holds user text, longest key 123 chars; the only key without a TTL is `qcm` (T-B1-5) |
| `api_rate_limit_outage.py`, `api-rate-limit-outage.txt` | Same burst: Redis up 5 allowed; Redis killed 9, 6 and 10 of 12 allowed (per worker, up to 2 × 5); after a Redis restart the counts start again (no persistence; accepted: an attacker cannot restart Redis) |
| `api_redis_killed.py`, `api-redis-killed.txt` | Redis `kill -9`: register, login, upload, ingestion, search (`bypass`), delete all work; `/ready` `200` with `redis: down`; back to `up` after restart |
| `api-cache-endpoint.txt` | `/api/system/cache`: `401` without login; counters and settings only, no user, case or question data; global across users (T-B1-9) |
| `redis_direct_checks.py`, `redis-direct-checks.txt` | Real Redis: a poisoned version key, `WRONGTYPE` at the semantic key or at a limiter key each open the breaker and switch shared limits to per-process (T-B1-4); a semantic entry 6 s old with a 3 s TTL is served (T-B1-3); TTL of every key; `SCRIPT FLUSH` (as after a restart) is handled |
| `browser_check.js`, `browser-searches.json`, `01`-`08*.jpg` | Browser walkthrough below |

Logs of all API processes and the worker (989 lines) were searched for every question, secret,
password and email used: none found except emails sent as a forged `X-Forwarded-For`, which
uvicorn's access log prints as the client address (pre-existing proxy-header setting, T-A3-12).

## Browser walkthrough (Playwright, 1280 x 900)

1. `01-documents-ready.jpg`: sample judgment uploaded through the Documents page, ingested by the real worker.
2. `02-first-question-miss.jpg`, `03-same-question-hit.jpg`: the same question twice; identical answer and sources (`miss`, then `hit`).
3. `04-reworded-semantic-hit.jpg`: "compensation rate" instead of "rate of compensation": `semantic-hit`, same answer.
4. `05-liable-miss.jpg`, `06-not-liable-WRONG-semantic-hit.jpg`: "Is the builder liable ...?" then "Is the builder not liable ...?": the second shows the answer to the first question under the negated question, with no sign that it was reused (T-B1-1).
5. `07-redis-frozen-still-answers.jpg`, `08-redis-frozen-documents-page.jpg`: Redis frozen with `SIGSTOP`: search answers (`bypass`) and the Documents page loads.

## Not tested

- The Docker Compose stack itself (images not built here); compose's Redis flags were exercised on a local `redis-server` with the same settings.
- A real LLM (the echo stand-in shows reuse but not answer quality); load beyond a few concurrent requests; Redis with TLS or a password; Redis Cluster or Sentinel.
- `LLM_TIMEOUT_SECONDS` expiry end to end (same `LLMUnavailableError` path as the LLM-down test; unit-tested by the developer).
