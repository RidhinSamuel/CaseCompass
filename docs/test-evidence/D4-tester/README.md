# D4 tester (backend defects batch)

Independent test of batch D4 on branch `ticket/D4-backend-defects` (commit 5c1eec9). No UI is touched, so no browser
evidence. Everything here ran against real Postgres 16 + pgvector, Redis 7.0 (behind a delaying TCP proxy where
noted) and uvicorn. Not available: Docker (no `docker compose config`), a real LLM, the re-ranker model (offline),
RabbitMQ was not used (publishing is stubbed in the retry tests).

| File | What it shows |
|---|---|
| `results.txt` | All measured numbers (latency with +60/+100/+240 ms Redis, login spray, simultaneous correct logins, in-flight leak after `kill -9`, LLM cap under slow Redis, SQL vs Python blank rule, migration lock_timeout) |
| `latency_slow_redis.py` | T-B1-6 re-measurement (reuses the B1 retest method and `../B1-tester/delay_proxy.py`) |
| `login_spray.py` | T-R1-2: 150 wrong guesses, and N simultaneous correct logins |
| `inflight_leak_kill_worker.py` + `_run3.txt` | T-D4-1: lost `leave()` after `kill -9` of a worker |
| `llm_cap_slow_redis.py` | T-D4-5: LLM cap 4 with 2 workers behind a +100 ms Redis |
| `blank_sql_vs_python.py` | T-B2-7/8: SQL regex against the Python rule for every code point |
| `guard_attack.py` + `.txt` | T-B1-10: 28 different-answer pairs and 20 paraphrases against the wording guard |

Tests added: `backend/tests/unit/test_d4_tester.py` (strict xfail for T-D4-1, -2, -3), `backend/tests/functional/test_d4_tester_db.py`
(12 parallel retries, worker claim between read and UPDATE, odd Unicode case ids).
