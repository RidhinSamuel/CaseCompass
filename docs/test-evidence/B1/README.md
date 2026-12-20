# B1 evidence: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed as Won't do)

Branch `ticket/B1-redis`, 2026-12-20. All numbers below come from real runs on this machine.

## Setup

- Backend `uvicorn app.main:app --workers 2` on Postgres 16 + pgvector (migrated), Redis 7.0.15
  (`maxmemory 64mb`, `allkeys-lru`, no persistence), the real MiniLM embedder and the real
  cross-encoder re-ranker. The LLM is `ci/fake_llm.py` (the CI stand-in), so no real model
  latency is included; `latency-fake-llm-1500ms.json` adds a simulated 1.5 s answer time.
- No RabbitMQ here: a small loop called the real `process_document` for pending documents
  (real chunker, embedder, database writes and cache version bump), standing in for the consumer.
- Corpus: `samples/Meera_Raghavan_v_Coastline_Builders.pdf` plus two short notes.
- The compose stack itself was not built in this sandbox. `ci/api_smoke.sh` (with the new
  cache-hit steps) was run against the local backend and printed `SMOKE OK`.

## Files

| File | What it shows |
|---|---|
| `latency-fake-llm-instant.json` | Miss vs exact hit vs semantic hit, fake LLM that answers at once: median miss 459 ms, exact hit 12.5 ms, semantic hit 30.7 ms (10 questions; 7 of 10 rewordings reached the 0.95 threshold). Per-rewording cosine similarity and result are listed |
| `latency-fake-llm-1500ms.json` | Same with a simulated 1.5 s LLM: miss 1950 ms, exact hit 8.1 ms, semantic hit 33.7 ms |
| `physical-check.txt` | One user: miss, identical hit, semantic hit, upload while the document is pending (not cached), after ingestion (new version, then hit), Redis `kill -9` (searches `200`, `X-Cache: bypass`, `/ready` `200` with `redis: down`), Redis back (miss, then hit) |
| `rate-limit-two-workers.txt` | 2 uvicorn workers, limit 3 a minute, 8 searches: 3 allowed with Redis, 6 without, 6 with `REDIS_URL` at a dead port |
| `measure_cache_latency.py`, `physical_check.sh` | The scripts that produced the above |

## Not shown

- Cross-user isolation, poisoned values, never-cache rules and the semantic boundary
  (0.949 vs 0.9501) are covered by automated tests, not by these files.
- The three rewordings that missed (cosine 0.89, 0.94, 0.90) show the cost of a 0.95 threshold.
- No screenshots: the web app does not display the cache outcome (the API returns `cache` and
  the `X-Cache` header). The latency script and its JSON are the evidence.
- Times are single-machine loopback numbers with n = 10 per kind, not a load test.
