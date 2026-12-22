# Case Compass

> Ask plain-English questions about your own legal documents and get answers grounded in, and cited from, those documents only.

[![CI](https://github.com/RidhinSamuel/CaseCompass/actions/workflows/ci.yml/badge.svg)](https://github.com/RidhinSamuel/CaseCompass/actions)
![Python](https://img.shields.io/badge/python-3.11+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)
![React](https://img.shields.io/badge/react-18-61dafb)
![Postgres](https://img.shields.io/badge/postgres-16%20%2B%20pgvector-336791)

**🎬 Video walkthrough (2:49, narrated):** [`docs/CaseCompass_Walkthrough.mp4`](docs/CaseCompass_Walkthrough.mp4)  
**📄 Project walkthrough (PDF with screenshots):** [`docs/CaseCompass_Project_Overview.pdf`](docs/CaseCompass_Project_Overview.pdf)

---

## Table of contents

1. [What it is](#1-what-it-is)
2. [The problem](#2-the-problem)
3. [How it works (approach)](#3-how-it-works-approach)
4. [Screenshots](#4-screenshots)
5. [Architecture](#5-architecture)
6. [The AI/ML pipeline in detail](#6-the-aiml-pipeline-in-detail)
7. [Data model](#7-data-model)
8. [API reference](#8-api-reference)
9. [Frontend](#9-frontend)
10. [Security and privacy](#10-security-and-privacy)
11. [How I measured whether it works](#11-how-i-measured-whether-it-works)
12. [Getting started](#12-getting-started)
13. [Configuration reference](#13-configuration-reference)
14. [Project structure](#14-project-structure)
15. [Known limitations and what I'd improve](#15-known-limitations-and-what-id-improve)
16. [License](#16-license)

---

## 1. What it is

**Case Compass** is a full-stack **Retrieval-Augmented Generation (RAG)** application for legal research.

A lawyer, judicial officer or law student:

1. **uploads** judgments, case files or notes (PDF or pasted text), optionally tagged with a case ID;
2. the system **reads, splits and embeds** each document in the background;
3. the user **asks a question** in plain English ("What compensation did the court award for the delay?");
4. Case Compass **finds the most relevant passages in that user's own documents** using hybrid search (meaning + BM25 keywords, fused and re-ranked), and an LLM (Google Gemini) **writes an answer using only those passages**, returned together with the source passages and their scores.

Every user's documents are **private by construction**: each stored passage carries its owner's id, and every search is filtered by it in SQL, so one user's question can never retrieve another user's text, however similar it is.

## 2. The problem

Legal work is document-heavy. A single matter can involve dozens of long judgments, pleadings and contracts, and the answer to a question ("Was force majeure accepted?", "What interest rate was awarded?") is often one paragraph buried in one of them.

- **Keyword search** misses paraphrases ("compensation" vs. "interest for the delay").
- **A general chatbot** answers from its training data, may invent case law, and cannot see the user's private files.
- **Pasting files into a chatbot** doesn't scale past a few documents, and sends confidential material to a third party in full every time.

**Goal:** a tool that searches *your* documents by meaning as well as by exact terms, answers only from what it finds, shows where the answer came from, keeps each user's data isolated, and stays responsive when many large files are uploaded at once.

## 3. How it works (approach)

| Problem | Design choice |
|---|---|
| Find relevant passages by meaning | Split documents into ~800-character overlapping chunks, embed each with `all-MiniLM-L6-v2` (384-dim), store vectors in **PostgreSQL + pgvector** |
| Don't miss exact legal terms, names, section numbers | **Hybrid search**: dense vector search + **BM25** keyword search (computed in SQL), merged with **Reciprocal Rank Fusion**, then a **cross-encoder re-ranker** picks the final 5 |
| Know whether retrieval actually works | **RAGAS evaluation** on 150 labelled questions over 13 judgments; old vs new pipeline compared on a held-out test split ([§11](#11-how-i-measured-whether-it-works)) |
| Avoid made-up answers | LLM prompt restricts it to the retrieved passages and tells it to say *"I could not find that in your documents"* otherwise; the passages are returned to the UI as citations |
| Keep users' data separate | `user_id` copied onto every chunk; **every** retrieval query has `WHERE user_id = :current_user` |
| Uploads must stay fast | API saves the document and publishes a job to **RabbitMQ**; separate **worker** processes do the slow chunk + embed work and can be scaled horizontally |
| Run without paid embedding APIs | Embeddings run **locally** via `fastembed` (ONNX Runtime, CPU or GPU); a Hugging Face Inference API backend is available as an alternative |
| PDFs | Text extracted with **PyMuPDF**; size, type and "is this really a PDF" checks; scanned and password-protected files are rejected with clear errors |

## 4. Screenshots

Captured from a real, fully local run: FastAPI + ingest worker + PostgreSQL/pgvector + RabbitMQ + the Vite dev server, with MiniLM embeddings and an open-source **Qwen2.5-3B-Instruct** model served locally (see [Run fully offline](#run-fully-offline-with-an-open-source-llm)). The document is the included fictional judgment [`samples/Meera_Raghavan_v_Coastline_Builders.pdf`](samples/Meera_Raghavan_v_Coastline_Builders.pdf).

**Asking a question:** the answer, followed by the exact passages it was built from, labelled "Match 1 of 5" and so on in ranked order (no percentage: the API `score` is a ranking value, not a probability).

![Search answer](docs/screenshots/05-search-answer.jpg)

| Documents: uploaded PDF, ingested into 5 chunks | Dashboard |
|---|---|
| ![Documents](docs/screenshots/03-documents.jpg) | ![Dashboard](docs/screenshots/04-dashboard.jpg) |

| Privacy: a second user asks the same question and gets nothing | Register |
|---|---|
| ![Isolation](docs/screenshots/07-isolation.jpg) | ![Register](docs/screenshots/02-register.jpg) |

All retrieved passages: [`docs/screenshots/06-search-citations.jpg`](docs/screenshots/06-search-citations.jpg)

## 5. Architecture

```mermaid
flowchart LR
    UI["React + Redux Toolkit<br/>(Vite, TypeScript)"] -- "/api (httpOnly cookie or Bearer JWT)" --> API["FastAPI<br/>(stateless access tokens)"]
    API -- "save document<br/>status = pending" --> PG[("PostgreSQL 16<br/>+ pgvector")]
    API -- "publish {document_id}" --> MQ[["RabbitMQ<br/>durable queue"]]
    MQ -- consume --> W1["Ingest worker 1"]
    MQ -- consume --> W2["Ingest worker N"]
    W1 & W2 -- "chunks + 384-d vectors<br/>status = ready" --> PG
    API -- "hybrid search<br/>WHERE user_id = me" --> PG
    API -- "question + top passages" --> LLM["Google Gemini<br/>(OpenAI-compatible API)"]
    API -. "answer cache + rate-limit counters<br/>(optional, fails open)" .-> RD[("Redis")]
    W1 & W2 -- "users.docs_version + 1<br/>in the transaction that marks it ready" --> PG
```

**Upload path:** browser → `POST /api/documents/upload` → PDF text extracted → `documents` row saved as `pending` → job published to RabbitMQ → API returns `201` immediately.

**Ingestion path:** worker consumes the job → marks document `processing` → chunks text → embeds all chunks in batches of 32 → replaces the document's chunks and marks it `ready` in one transaction (or `failed` with a stored reason, which the user can retry from the UI). See [Ingestion reliability](#ingestion-reliability) for redelivery, retries and stuck documents.

**Query path:** browser → `POST /api/search` → (with Redis: look the question up in the [query cache](#redis-optional-query-cache-and-shared-rate-limits), one Redis round trip, exact repeats only by default; a hit returns here) → embed question → one SQL query does vector + keyword search restricted to the user (and optionally a case) → top-k passages put into the prompt → Gemini answers → API returns `{answer, hits[]}`.

**Why a queue?** Embedding is CPU-heavy. Doing it inside the request would make uploads slow and let a burst of uploads starve the API. With a queue, the API stays fast, messages survive restarts (durable queue + persistent messages), and throughput scales by adding worker containers. `prefetch=4` stops one worker hoarding jobs.

#### Ingestion reliability

What the worker (`app/workers/ingest_worker.py`), the queue client (`app/queue/rabbitmq.py`) and the sweeper (`app/workers/requeue.py`) guarantee:

- **Idempotent.** Only `pending` and `processing` documents are worked on; a message for a `ready` or `failed` document is skipped without embedding. The chunk write takes a row lock on the document, deletes its old chunks and inserts the new set in one transaction, and migration `0004` adds a unique constraint on `(document_id, chunk_index)`. A redelivered job therefore leaves exactly one set of chunks. A document deleted while it is being embedded ends cleanly with no orphan chunks (the delete waits for the write, then cascades).
- **Bounded retries.** Each attempt is counted in `documents.doc_metadata["ingest"]["attempts"]`. A transient error (database connection lost at any step, including the claim and the failure write, `ConnectionError`, `TimeoutError`) raises `TransientError`: the consumer republishes the message to `<queue>.retry` with a delay of `INGEST_RETRY_BACKOFF_SECONDS` x 2^(attempt-1) (capped at 5 minutes), which RabbitMQ dead-letters back to the work queue. Any other error fails the document at once. After `MAX_INGEST_ATTEMPTS` the document is `failed` and the reason is stored in `doc_metadata["ingest"]["error"]` (the raw text is capped at 500 characters and never returned by the API; the document API returns only `failure_reason`, one of three fixed sentences chosen by `ingest.code` (`timeout`, `corrupt`, `error`), and the Documents page shows it for failed documents). Retrying a failed document from the UI starts a fresh count. The counter is read defensively: the API drops any client-supplied `ingest` key from document metadata, and the worker and sweeper treat a missing, non-integer or negative `attempts` as 0 (an absurdly large one is capped at 1,000,000 and counts as exhausted, so reasons and logs stay short), and a `doc_metadata` that is not a JSON object is treated as `{}`, so a bad row cannot crash them. A row the database driver cannot decode at all (for example an `attempts` number with more than 4300 digits, written directly to the database) is failed on its own with `code` `corrupt`, by a plain SQL update that never decodes the old value; it does not stop the sweeper or other documents. Before a retry the worker puts the document back to `pending` (the count is kept).
- **Dead-letter queue.** Malformed JSON, a message without a valid `document_id`, or a non-transient exception is copied to `<queue>.dlq` (with an `x-death-reason` header) and acked, so a poison message never blocks the queue. A transient error on the last attempt marks the document `failed` and the message is acked (the consumer only dead-letters a transient error if the document's own attempt count and the message's disagree). Error text in a dead-lettered message is truncated (an invalid message shows at most 200 characters of its payload). If that copy cannot be published the original is requeued, never dropped. The DLQ is inspected in the RabbitMQ management UI; nothing consumes it. The work queue is still declared exactly as before (durable, no arguments), so existing deployments do not need to recreate it.
- **Stuck documents.** The sweeper re-publishes documents that stayed `pending` for `PENDING_REQUEUE_AFTER_SECONDS` (queue was down at upload), and resets `processing` documents whose `updated_at` is older than `PROCESSING_TIMEOUT_SECONDS` (worker died; a live worker refreshes `updated_at` from a timer thread every `PROCESSING_TIMEOUT_SECONDS / 3` seconds (at least 1) while it embeds, and after each batch of 32 chunks, so even one very slow batch is not mistaken for a dead worker; a frozen or killed process cannot beat, which is what the sweeper is for; the beating also has a hard deadline, `PROCESSING_MAX_SECONDS`, default 0 = 3 x `PROCESSING_TIMEOUT_SECONDS`: after that long on one document the worker stops refreshing `updated_at`, so a hung embedding call goes stale and the sweeper recovers it). If the database is unreachable the sweep stops at the first connection error instead of trying every remaining document to `pending` and re-publishes them; documents that already used all attempts become `failed`. The worker runs it every `INGEST_SWEEP_INTERVAL_SECONDS` (0 turns that off); one-off run: `uv run python -m app.workers.requeue`. It uses `FOR UPDATE SKIP LOCKED`, so replicas do not sweep the same row, the sweeper first selects only the ids of stuck documents, then loads, locks and commits each document on its own (one bad row is logged and skipped or failed, the rest of the batch continues), and it logs the counts when something was stuck.
  - **Worst-case recovery delay.** After a `kill -9` of the worker, or a failed release before a retry, a document is recovered only after `PROCESSING_TIMEOUT_SECONDS` (default 900 s) plus up to one sweep interval `INGEST_SWEEP_INTERVAL_SECONDS` (default 300 s), so about 900 + 300 s = 20 minutes. With `INGEST_SWEEP_INTERVAL_SECONDS=0` the in-worker sweeper is off and stuck documents stay stuck until `python -m app.workers.requeue` is run (for example from cron). A redelivered message that is skipped as "fresh" is not re-published later with a delay; the sweeper is the only recovery path.
- **Duplicate deliveries.** A message for a document that is `processing` with an `updated_at` newer than `PROCESSING_TIMEOUT_SECONDS` is skipped and acked without counting an attempt, so concurrent duplicates cannot burn a healthy document's attempt budget. Consequence: if a worker is killed, a redelivered message is skipped while the timestamp is still fresh, and the sweeper recovers the document after `PROCESSING_TIMEOUT_SECONDS`.
- **Startup connection retry.** `RabbitMQClient.connect_with_retry()` (used by the worker's consumer) retries a refused or failed broker connection every `RABBITMQ_CONNECT_RETRY_SECONDS` (default 2) for up to `RABBITMQ_CONNECT_TIMEOUT_SECONDS` (default 120; 0 = one attempt), then raises and the worker exits non-zero. Reason: `aio_pika.connect_robust` reconnects only after a first success, so a worker that started before RabbitMQ opened its AMQP port used to crash at once (seen in CI). In compose, RabbitMQ's healthcheck is `rabbitmq-diagnostics check_port_connectivity` (the earlier `ping` passed before the listener was open) and the worker has `restart: on-failure:5` as a second safety net. Unit tests: `test_connect_with_retry_*` in `tests/unit/test_rabbitmq.py`.
- **Graceful shutdown.** On SIGTERM or SIGINT the worker finishes the job in flight, acks it, closes the channel (unstarted prefetched messages go back to the queue) and exits.

Verified with fake aio-pika objects and a real Postgres. Redelivery after `kill -9`, the retry queue's TTL dead-lettering and SIGTERM handling were checked by hand against a local RabbitMQ 3.12, outside CI and outside containers; there is no automated test against a real broker yet, and behaviour in a container (the compose file sets no `stop_grace_period`, so Docker's 10 s default applies) is not verified.

#### Redis (optional): query cache and shared rate limits

Redis does two jobs and is **never required**. With `REDIS_URL` empty (the default outside Docker Compose) there is no cache and the rate limits are counted per API process, exactly as before. If Redis is configured but down, slow or erroring, the app behaves the same way: nothing a user does can fail because of Redis, and `/ready` still returns `200` (its body reports `"redis": "up" | "down" | "disabled"`). Code: `app/core/redis_client.py` (connection), `app/services/cache.py` (query cache), `app/services/question_guard.py` (wording guard for the optional semantic matching), `app/services/docs_version.py` (the documents version, in Postgres), `app/core/rate_limit.py` (limits).

- **Connection and failure handling.** One lazily created synchronous `redis-py` client per process (the search route, its background counter writes and the limiter are all synchronous code; none runs on the event loop; the ingest worker does not use Redis at all). Connect and command timeouts are `REDIS_TIMEOUT_SECONDS` (0.25 s) and redis-py's own retries are off. After a connection error, a timeout or a "still loading" reply a circuit breaker skips Redis for `REDIS_COOLDOWN_SECONDS` (5 s) so an outage does not add the timeout to every request; the first call after that probes again. A *data* problem (a key of the wrong type, a value that cannot be parsed, a refused write because Redis is full) fails that one call only and does not open the breaker, so one poisoned key cannot switch shared rate limits off (T-B1-4); a wrongly typed cache key is deleted and the search runs as a miss. The outage is logged as a warning at most once a minute (host, port and error class only: never the URL, which can hold the password, and never keys or values) and the recovery once. A password goes in the URL (`redis://:password@host:6379/0`, `rediss://` for TLS). Every key starts with `cc:{APP_ENV}:`.
- **What the query cache stores.** Only the final answer and its sources (hits with text and scores) of a `POST /api/search`, for the user who asked. Key = user id, case id (hashed), the user's *documents version*, a fingerprint of the settings that shape an answer (`top_k`, retrieval and re-rank settings, embedding and answer model names, the system prompt) and the hash of the normalised question (Unicode NFKC, case-folded, whitespace collapsed). Keys never contain question text or the case id, and an exact entry stores no question text either (an entry of the optional semantic list stores the question as asked, for the wording guard). The value carries its `user_id` and case, which are checked again on every read.
- **Invalidation without scanning, kept in Postgres (T-B1-2).** The documents version is `users.docs_version`, a column in Postgres (migration `0006`), not something Redis holds. It goes up by one in the **same database transaction** as every upload, delete, retry and finished ingestion (`bump_docs_version` in `app/services/docs_version.py`; the ingest worker does it in the transaction that replaces the chunks and marks the document `ready`). A search reads it from the user row `get_current_user` already loads for authentication, before it retrieves anything, so it costs no extra query, and it is part of every cache key. A failed Redis write, an open circuit breaker or a full Redis can therefore no longer lose an invalidation: the version was never in Redis. After a bump every older entry of that user is simply never looked up again and ages out by TTL or LRU. An answer computed while a change commits is filed under the older version and is not looked up after the commit. Other users are not touched. (The original design kept a random version token in Redis; the independent tester showed that a lost bump served a deleted document's text from the cache while Redis was healthy.)
- **One lookup round trip, exact repeats by default (T-B1-1, T-B1-6).** A search makes one Redis call to look up (a pipeline: the exact key and, if semantic matching is on, the semantic list) and one to store a miss. The counters are written after the response is sent, and the shared rate limits are more calls: the two search limits (per minute and per day) are now ONE Redis call (`hit_all` in `core/rate_limit.py`, one Lua script that records nothing unless both allow), and a miss adds the global LLM cap (checked before the LLM call); a miss is therefore 4 Redis round trips before the response (limits, lookup, LLM cap, store) and a hit 2 (limits, lookup). The exact key is a hash of the normalised question. **Semantic matching is off by default** (`QUERY_CACHE_SEMANTIC_THRESHOLD=1.0`): the tester measured, with the app's own MiniLM embedder, that at the former default 0.95 an answer was reused for **9 of 40 (22.5 %)** question pairs that need different answers (negation "liable" / "not liable" scored 0.9959, swapped parties 0.9895, "within" / "after 30 days" 0.9799, "accepted" / "rejected" 0.957), and 0.99 still reused 2 of 40, so no threshold separates them; in a legal-answer app a wrong reused answer is worse than a slow one. To switch it on, set the threshold below 1.0 knowingly (and keep `QUERY_CACHE_MAX_ENTRIES_PER_USER` above 0): the question is then embedded with the same MiniLM model retrieval uses (the embedding is passed on to the search on a miss) and compared by cosine similarity with the user's recent entries for the same case, version and settings, newest first, cut to `QUERY_CACHE_MAX_ENTRIES_PER_USER` (50), scanned in full (not a vector index; dozens of entries per user, not thousands). An entry is reused only if it reaches the threshold **and** a lexical guard (`question_guard.py`) agrees: same numbers in the same order, same negation words (no, not, never, without, -n't, ...), same capitalised words after the first (names of parties) in the same order, and the same content words in the same order (stop words, plural endings, capitalisation and punctuation may differ). Each semantic entry stores its write time and is ignored after `QUERY_CACHE_TTL_SECONDS` even though the list as a whole lives longer (T-B1-3). `QUERY_CACHE_ENABLED=false` turns the whole cache off.
  - **Measured on the tester's data** (`docs/test-evidence/B1-fix/guard_results.txt`, from `measure_guard.py`; 40 different-answer pairs and 10 paraphrases, cosines from the app's embedder in `B1-tester/semantic-pairs.json`): with cosine alone at 0.95, **9 of 40** wrong reuses and 8 of 10 paraphrases reused; at 0.97 6 and 7; at 0.98 4 and 7; at 0.99 2 and 1. With the guard added: **0 of 40** wrong reuses at every threshold and 1 of 10 paraphrases reused at 0.95 to 0.98 (0 at 0.99); the guard alone lets 2 of the 10 paraphrases through and none of the 40 different-answer pairs. 20 further different-answer pairs the developer wrote while hardening the guard: 0 let through. Those 20 pairs are not independent of the guard's design (one of them exposed an earlier looser rule that allowed one extra word), and the guard was written with the tester's 40 pairs in view, so 0 of 40 is a best case, not a guarantee; the guard is a heuristic and the default stays off. In short: with the guard the semantic cache is nearly an exact-repeat cache that also ignores stop words and plural endings, which is why it is not worth switching on today.
  - **Retest with independent pairs** (`docs/test-evidence/B1-retest/guard_attack.py` and `guard_attack.txt`, 54 different-answer pairs and 25 paraphrases written by the retester, cosines from the app's MiniLM): the guard treats modal verbs, prepositions, conjunctions, quantifiers, pronouns, wh-words and tense auxiliaries as stop words, and its tokeniser drops `>`, `<`, minus signs, currency symbols, `½` and the letter in `12(a)`, so at 0.95 it still lets **25 of 54 (46 %)** wrong reuses through ("must" / "may", "by" / "to the bank", "and" / "or", "some" / "all", `> 5000` / `< 5000`, `12(a)` / `12(i)`), 5 of 54 at 0.99, while it reuses 9 of 25 paraphrases at 0.95. The pairs aim at the stop-word list on purpose, so this is an attack rate, not a rate for ordinary questions. Through an API started at 0.95, 8 of 8 such pairs came back `semantic-hit` with the other question's answer. **After D4 (T-B1-10, fixed, retest not yet done):** the guard compares the whole token sequence (above). With the retester's own script, `may_share_answer` alone passes **0 of the 54** different-answer pairs (before: the guard let 25 through at 0.95 together with the cosine; the decimal comma `1,5` / `15` that the first rewrite still let through is now refused) and **5 of the 25** paraphrases (guard only, cosine not applied). The pairs were written against the old stop-word list, so this proves the listed bypass classes are closed, not that the guard is safe on unseen questions: it is still a spelling check, not understanding (a synonym, `5` / `five` or an extra word is a miss, regular plurals count as the same word). Semantic matching stays off by default; tests: `tests/unit/test_d4_question_guard.py` and the 14 former xfail cases of `test_b1_retest.py`.
- **Time budget (T-B1-6, T-B1-11).** All the Redis calls of one search together (the search limits, the cache lookup, the LLM cap, the store) share one budget, `QUERY_CACHE_BUDGET_MS` (150), set by `redis_time_budget` in `core/redis_client.py` and enforced by the gate before each call: if the time already spent plus the longest reply seen in this request would pass the budget, the call is skipped (limiters count in process for that call, the cache is skipped) and the circuit breaker stays closed. A request therefore pays at most the budget plus one reply: with replies of 60 ms it makes 2 calls (limits, lookup) and skips the rest (`test_a_slow_redis_cannot_add_more_than_the_budget_to_a_search`, round trips counted against a fake Redis that sleeps 60 ms per call; not re-measured against the delay proxy). The first call, the shared search limit, is always made, so a Redis slower than the budget still costs a search one reply, bounded by `REDIS_TIMEOUT_SECONDS` (a timeout opens the breaker as before). When the cache spends the budget (or finds the request's budget spent), **only the cache** skips itself for `REDIS_COOLDOWN_SECONDS` (`QueryCache.cooling_down`); the gate's breaker is not tripped, so the shared login, register, search and LLM limits stay shared across processes while Redis is merely slow (T-B1-11, `test_spending_the_cache_budget_does_not_switch_shared_rate_limits_off`). The earlier measurements below were taken before this change and are kept as history:
  | Redis reply delay | Miss | Hit | What happened |
  |---|---|---|---|
  | no Redis | 125 | 125 | `bypass` |
  | none (0 ms) | 127 | 5.0 | 20 hits, 20 misses |
  | +30 ms | 250 | 98 | cache kept (60 ms of cache time per miss, inside the budget); the other 60 ms of the miss are the two shared search limits |
  | +100 ms | 124 | 124 | the first search spent 200 ms on the cache, the breaker opened, the other 39 searches were `bypass` (the tester measured 1036 / 517 on the earlier code) |
  | +250 ms | 125 | 125 | every reply beyond the timeout: `bypass` |
  | +100 ms, budget raised to 1000 | 531 | 309 | cache never bypassed: a hit is 3 round trips (two search limits and one lookup), still slower than no cache |

  (The paragraph above and the tables describe the code before D4: the budget then covered only the cache's calls and the cache opened the shared breaker.)

  Retest on the real stack (`docs/test-evidence/B1-retest/latency_slow_redis.jsonl`: one uvicorn worker, Postgres, the real MiniLM embedder and re-ranker, an LLM stand-in that answers at once, the tester's delay proxy, rate limits on but never reached; 20 new questions asked twice, median ms):

  | Redis reply delay | First ask | Second ask | What happened |
  |---|---|---|---|
  | no Redis | 116 | 118 | `bypass` |
  | none (0 ms) | 113 | 5.2 | 20 misses, 20 hits |
  | +30 ms | 273 | 101 | 20 misses, 20 hits: a miss pays 5 round trips, a hit 3 |
  | +60 ms | 424 | 192 | the budget never trips (two cache calls = 120 ms); a hit is slower than no Redis |
  | +100 ms | 116 | 118 | `bypass`; in 20 s of back-to-back searches one search every 5.8 s probed Redis and took 627 ms |
  | +250 ms | 127 | 128 | `bypass` (every reply past the 0.25 s timeout) |

  With an LLM stand-in that takes 1.5 s (`latency_slow_redis_llm1500ms.jsonl`), a hit is still a large win (191 ms at +60 ms against 1619 ms without Redis) and a miss costs 1923 ms against 1619. Breaker timing (`breaker_recovery.json`): a 0.6 s Redis stall cost one search 376 ms, the next searches were `bypass` for 5.06 s, then hits resumed. The budget does not protect against one reply that takes longer than the whole budget: that reply is waited for (up to `REDIS_TIMEOUT_SECONDS`) and then the breaker opens.
- **What is never cached.** An LLM error or timeout (nothing is returned to cache), an empty retrieval, any answer that says "I could not find that in your documents", and any answer computed while one of the user's documents (in that case, if the search names one) is `pending` or `processing`, because that answer may be missing a document that is about to become searchable. No cache work is done at all while the circuit breaker is open or the time budget is spent.
- **Eviction.** Each entry has a TTL (`QUERY_CACHE_TTL_SECONDS`, 3600), the per-user counters hash has a 30 day TTL, and every other key the app writes has one too. In Compose, Redis runs with `--maxmemory 128mb --maxmemory-policy allkeys-lru --save "" --appendonly no`: when it is full the least recently used keys go, and nothing is persisted (it is a cache). The Redis service is not published to the host. **Any other Redis you point `REDIS_URL` at should use `maxmemory-policy allkeys-lru` (or `volatile-lru`; every key here has a TTL) and a `maxmemory` limit.** Correctness no longer depends on it (the documents version is in Postgres, so even a full `noeviction` Redis cannot serve a deleted document's text), but with `noeviction` a full Redis refuses the cache's writes, so it simply stops caching and the shared rate limits fall back to in-process counting for that call, instead of evicting old entries.
- **What the client sees.** `POST /api/search` returns `cache` in the body and `X-Cache` as a header: `hit` (same question), `semantic-hit` (a very similar one), `miss` (answered now) or `bypass` (the cache was not used: Redis not configured, down, or `QUERY_CACHE_ENABLED=false`). A hit is shown under the question as asked. `GET /api/system/cache` (login needed) returns **the caller's own** hit, semantic-hit, miss, bypass and store counters (kept per user in Redis, shared by all processes while it is up, else this process's own) and the hit ratio; one user can no longer see how much others search (T-B1-9), and the response holds no case or question data. Each search outcome is also logged at INFO with this process's running totals (no user, case or question data).
- **Rate limits.** The in-process `SlidingWindowLimiter` keeps its contract (`hit`, `check`, `clear`, `reset`). A limiter created with a name (search per minute and per day, login per email and per IP, register, and the global LLM call cap) keeps its counters in Redis, in one sorted set per key updated by a small Lua script (check and record are one atomic step; timestamps are Redis server time, so replicas with different clocks agree; the set never holds more than `limit` entries; keys hash the email or IP). All API processes and replicas then enforce **one** combined limit, and `LLM_REQUESTS_PER_MINUTE` is a global cap. If Redis is unavailable the limiter counts in process for that call: it never lets requests through unlimited, but with N processes the limit is up to N times the setting until Redis is back.
- **Search limits still apply to cache hits** (a lookup costs an embedding), but a hit never reaches the LLM and so does not use the LLM call cap. This differs from the first draft of CC-061, which said a hit should not consume the search quota; the owner can change it.

Measured before the fixes below (the version token still in Redis, semantic matching on at 0.95; the exact-hit numbers still apply) with the real backend (2 uvicorn workers, Postgres 16 + pgvector, Redis 7, the real MiniLM embedder and re-ranker, the sample judgment plus two notes; the LLM is `ci/fake_llm.py`, so there is no real model latency: see the second table for what a slower LLM does). Median over 10 questions, HTTP round trip on loopback (`docs/test-evidence/B1/`):

| Search | CI fake LLM (answers at once) | Fake LLM with a simulated 1.5 s answer time |
|---|---|---|
| Miss (embed, SQL, re-rank, LLM) | 459 ms (p95 526) | 1950 ms (p95 2021) |
| Exact hit | 12.5 ms (p95 24) | 8.1 ms (p95 22) |
| Semantic hit (7 of 10 rewordings reached 0.95; measured at the former default, semantic matching is now off) | 30.7 ms (p95 50) | 33.7 ms (p95 63) |

The three rewordings that missed had cosine similarity 0.89, 0.94 and 0.90 to their original: a word added or reordered can fall below 0.95 even when a person would call it the same question, and with this embedder a lower-cased question without its question mark scored 0.94. That is the price of a high threshold. The opposite risk was measured by the independent tester (`docs/test-evidence/B1-tester/semantic-pairs.json`, 40 pairs of questions that need different answers, embedded with the app's MiniLM): at 0.95, **9 of 40 (22.5 %) would be served the other question's answer** (negation "liable" / "not liable" scored 0.9959, swapped parties 0.9895, "within" / "after 30 days" 0.9799, "accepted" / "rejected" 0.957); even 0.99 still reuses 2 of 40 while it keeps only 1 of 10 paraphrases. Through the running API all 6 such pairs tried came back as `semantic-hit` with the first question's answer, shown under the second question (tester defect T-B1-1, fixed: see above). Two uvicorn workers with `SEARCH_RATE_LIMIT_PER_MINUTE=3`: 8 searches by one user gave 3 allowed with Redis shared, 6 allowed without Redis (3 per process), and 6 allowed with `REDIS_URL` pointing at a port nothing listens on (falls back to per-process counting and still limits). With Redis killed with `kill -9` mid-run, searches kept returning `200` with `X-Cache: bypass` and `/ready` reported `"redis": "down"`; after Redis came back empty the next search was a `miss` and the one after a `hit` (`docs/test-evidence/B1/physical-check.txt`).

**Limits of this design** (listed again in section 15): the documents version lives in Postgres, but everything else about the cache is only as good as its keys: it is keyed on the documents, the settings fingerprint and the question text, so anything that changes an answer without changing those (for example a new Gemini model behind the same model name) is not seen until the TTL ends. Semantic matching is off by default and, when on, is a heuristic (see above). A different wording is a miss. The semantic list is scanned in full, so it does not scale to thousands of entries per user. Counters are per user and expire 30 days after their last write; there is no global counter any more. A shared Redis without a password is open to anyone on its network: keep it private and set `requirepass` outside the dev stack (the dev compose does not). Redis is not a security boundary for the answers: a cached answer is as private as Postgres only if Redis access is restricted. A single reply slower than the time budget is still waited for (see the table above).

## 6. The AI/ML pipeline in detail

### 6.1 Text extraction — `backend/app/services/pdf_extract.py`
- PyMuPDF reads each page with `sort=True` (natural reading order).
- The stored `source_filename` is only a base name (`clean_filename` in `documents.py`: directory parts and control characters dropped, Unicode spaces such as the no-break space become a plain space, a name without a stem such as `.pdf` is refused, at most 512 characters and the `.pdf` ending is kept).
- Rejects: non-PDF content (checked by the `%PDF-` magic bytes, not just the extension), password-protected files, files where **no** page has text (fully scanned or blank), files over 10 MB, PDFs with more than `MAX_PDF_PAGES` (500) pages (the declared page count is read before any page is), PDFs that take longer than `PDF_EXTRACT_TIMEOUT_SECONDS` (30 s) to read, and PDFs that yield more than `MAX_RAW_TEXT_CHARS` characters (all `422`). A malformed page tree (for example one page object listed thousands of times) is also a `422`, not a `500`.
- **The PDF is parsed in a separate process** (`app/services/pdf_isolation.py` starts `python -I -c ...` which runs `app.services.pdf_worker`, passing the bytes on stdin and reading one JSON line back). PyMuPDF holds the Python GIL inside single C calls, so on a hostile file (one content stream that inflates from 600 KB to 200 MB) a thread would freeze every request and could not be stopped; a process can be killed. The API only waits on pipes, so the event loop stays free. On timeout the child is killed (`SIGKILL`) and the answer is `422`. The child also caps its own address space (`PDF_EXTRACT_MEMORY_MB`, default 200, `0` = no cap, via `RLIMIT_AS`) and CPU time (timeout + 2 s, via `RLIMIT_CPU`) and sets its own `oom_score_adj` to 1000 so the kernel picks it before an API worker; if it dies on a limit the answer is `422` too. **Slots are shared fairly** (per API process): at most `PDF_EXTRACT_MAX_PARALLEL` (default 2) children run at once, one user may hold at most `PDF_EXTRACT_MAX_PER_USER` (default 1) of them, running or waiting (a further parse of the same user gets `429` at once), and a request waits at most `PDF_EXTRACT_QUEUE_WAIT_SECONDS` (default 1) for a free slot, then gets `503`. Both answers carry `Retry-After: 5`. When the client hangs up (`Request.is_disconnected`, polled every 0.2 s) the wait is dropped or the running child is killed and nothing is stored. The caps are per API process (no shared state), so with `WEB_CONCURRENCY=2` one user can still hold one slot in each process. **Fair between accounts (T-A3-11)**, also per API process: one client IP may run or wait for at most `PDF_EXTRACT_MAX_PER_IP` (default 1) parses however many accounts it registers (`429`); the last `PDF_EXTRACT_RESERVED_SLOTS` (default 1) slots are an *express lane* where a parse is stopped after `PDF_EXTRACT_EXPRESS_SECONDS` (default 8; answer `503` with `Retry-After`, not `422`, because the file may be fine) and which only a user who used less than that much reader time in the last 60 s may take; and when a slot frees up it goes to the waiting user (or address) who was served least recently (round-robin), not to the first asker. **Per address too (T-A3-14, D4):** the reader time used in the last 60 s is charged to the client IP as well as to the account, and the express lane needs both the account and its IP to be under `PDF_EXTRACT_EXPRESS_SECONDS`, so new accounts from one address share one allowance. With `REDIS_URL` set the usage is also written to Redis (`cc:{env}:pdfr:u:` and `:i:` keys, hashed, a 60 s window each) and read at admission, so the API processes of one deployment share it; the reads and writes run in a worker thread with a timeout, and without Redis, or while it is down or slow, each process counts alone. So a few accounts that keep slow PDFs in the reader (cost: one general slot per IP, and up to two express turns, about 16 s, per account **and per address** and minute: the lane closes only once the used time reaches 8 s, so the earlier text "one 8 s turn" was wrong) no longer keep a newcomer out. The design is deliberately small: plain dictionaries in the API process, no database or lock. **Residual risk (T-A3-14, fixed only in part, retest not yet done):** fresh accounts from a few addresses no longer lock others out, but every distinct address still has its own allowance, so many addresses (IPv6 /64s, proxies, a botnet) still keep the express lane busy. Re-measured after D4 (real uvicorn, 2 workers, the 610,929-byte hostile file, a victim uploading a one-page PDF every 0.5 s for 30 s, one run each, `docs/test-evidence/D4/pdf_fairness_results.txt`; victim `201` of attempts, before / after without Redis / after with Redis): fresh account per turn on 3 IPs 2/19, 13/22, 13/22; 6 accounts on 6 IPs 1/18, 2/18, 4/17; 8 accounts on 8 IPs 1/18, 0/18, 0/17. A per-IP upload rate limit or a global express budget would be the next step. With Redis down the counting is per process again. Retest A3d on uvicorn with 2 workers (victim uploading every 0.5 s): 8 accounts on 8 IPs, 0 of 19 uploads `201` in 30 s; 6 on 6 IPs, 8 of 23; a fresh account for every reader turn from 3 IPs, 3 of 29 in 45 s. One user can also hold a general slot in each process. A legitimate PDF that needs more than 8 s (a dense 500-page text PDF reads in 8.1 to 9.8 s) is read for 8 s and then refused with `503` when the other slot of its process is busy (3 users at once: 1 `201`, 1 `503` after 8.1 s, 1 `503` after 1.1 s). Shared counters need Redis (planned; the container is already in the compose file). **The child is sandboxed as far as Python allows:** it gets only `PATH`, `LANG` and `PYTHONDONTWRITEBYTECODE` in its environment (none of `DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `HF_TOKEN`, `RABBITMQ_URL`), runs with `python -I` in an empty temporary directory, and never imports `app.core.config`, so it cannot read `.env`. Its stdout is read in chunks up to `MAX_RAW_TEXT_CHARS` x 12 + 64 KB; more kills the child and gives `422`. It points file descriptors 1 and 2 at the null device before opening the PDF, so MuPDF's messages are dropped (only the result line goes to a private copy of stdout), and nothing it writes is logged, so document text cannot reach the logs. Measured with the real hostile file (610,929 bytes, one page inflating to 200 MB) against a running uvicorn: `/health` answered in at most 13 ms (median 2 ms) while the upload ran, and with `PDF_EXTRACT_TIMEOUT_SECONDS=2` the `422` came after 2.04 s; with the default 30 s the file is a valid PDF and is stored (`201` after 9.0 s, `/health` at most 11 ms). Before the change `/health` took 12.1 s during the same upload (tester defect T-A3-1). Retest defects T-A3-7 to T-A3-10 (slot starvation, secrets in the child, unbounded child output, memory budget) are fixed and verified by a second retest (`docs/REQUIREMENTS.md`). T-A3-11 (two accounts that keep slow PDFs in the reader fill every slot) was found by the second retest; before the fix 15 of 18 normal uploads of a third user were refused. After the fix, on real uvicorn (2 workers, defaults, the 610,929-byte hostile file that takes about 9.5 s to read, a third user on its own IP uploading a one-page PDF every 0.5 s for 21 s): 2 attacker accounts with 3 loops each on different IPs: 22 of 25 uploads `201`; 4 accounts with 2 loops each on different IPs: 8 of 17 `201` (the residual risk above); 4 accounts on one IP: 29 of 29 `201`. Independent retest A3d (same setup, 26 s): 2 accounts on 2 IPs 24 of 28, 2 or 4 accounts on one IP 31 of 31 and 32 of 32, 4 accounts on 4 IPs 14 of 23; 40 hang-ups left no reader, zombie or count behind (`docs/test-evidence/A3d/`). Unit tests with a stand-in reader: `tests/unit/test_a3_retest2.py` and `tests/unit/test_a3d_proxy_and_pdf_fairness.py`. Measured after the fix on uvicorn with 2 workers and `PDF_EXTRACT_TIMEOUT_SECONDS=3`: user A sent 20 hostile uploads 0.1 s apart and hung up after 0.5 s each; user B's five normal uploads took 0.15 to 0.25 s each (before: 30.1 s) and A got `429` for 15 of its uploads. Second retest on uvicorn with 2 workers and the default 30 s box: 100 abandoned bomb uploads from one user, the other user's 8 uploads `201` in at most 0.22 s, readers of hung-up requests killed within 0.57 s of starting, no zombie; the live readers' `/proc/<pid>/environ` held only the three variables above and `oom_score_adj` was 1000. Not measured in a real 2 GB container (the backend image cannot be built in the test environment: its `ghcr.io` uv base image is blocked).
- **Per-page extraction report.** A PDF can mix digital pages with scanned ones (e.g. a judgment followed by scanned annexures). Without OCR the scanned pages add nothing to search, so instead of silently dropping them every page is classified:

  | Page kind | Rule | Searchable? |
  |---|---|---|
  | Text | Has a text layer | ✅ |
  | Scanned | No text but has images, or an image covering ≥ 50 % of the page with < 200 characters of text (a header, page number or stamp) | ❌ |
  | Blank | No text, no images | ❌ |
  | Text with unread images | Text read, but images cover ≥ 25 % of the page | Partly |

  The report is saved in `doc_metadata.extraction` and returned in the upload response and document list. The UI warns immediately, e.g. *"Uploaded, but text was read from only 30 of 60 pages. Pages 31–60 look scanned…"*, and each document shows "Pages read: 30 / 60".

  ![Partly scanned PDF warning](docs/screenshots/08-partial-scan-warning.jpg)
- Strips NUL bytes (Postgres `TEXT` rejects them; some PDFs contain them).

### 6.2 Chunking — `backend/app/services/chunker.py`
- LangChain `RecursiveCharacterTextSplitter`, **800 characters with 120 overlap**.
- Tries to split on paragraph → line → sentence → word boundaries, in that order, so chunks stay readable.
- The overlap keeps a sentence that straddles two chunks retrievable from either.
- Example: the 1-page sample judgment becomes **5 chunks**.

### 6.3 Embeddings — `backend/app/services/embeddings.py`
- Model: `sentence-transformers/all-MiniLM-L6-v2` → **384-dimensional** vectors. Small, fast on CPU, good general-purpose semantic quality.
- `EMBEDDING_BACKEND=local` (default): `fastembed` on ONNX Runtime — no PyTorch, no API cost; `EMBEDDING_DEVICE=cuda` uses an NVIDIA GPU.
- `EMBEDDING_BACKEND=hf`: Hugging Face Inference API (needs `HF_TOKEN`).
- Both produce the same vectors, so you can switch without re-indexing. The model is loaded once per process and cached; the Docker image bakes it in so containers never download it at startup.

### 6.4 Hybrid retrieval — `backend/app/services/hybrid_search.py`
Four stages. The first two run in **one SQL statement**:

```
question ─┬─► dense: pgvector cosine, top 50 ──┐
          └─► BM25 (SQL), top 50 ─────────────┴─► RRF fusion (union, ≤100) ─► top 30 ─► cross-encoder re-rank ─► top 5
```

1. **Dense branch:** the top `RETRIEVAL_CANDIDATES` (50) chunks by cosine distance (`embedding <=> query`), using the HNSW index. The `user_id` filter is applied after the index scan, so the query raises `hnsw.ef_search` (`HNSW_EF_SEARCH`, 200) for its transaction. Otherwise a user could get back fewer than 50 rows when many users share the table.
2. **BM25 branch:** real **Okapi BM25**, computed in SQL over PostgreSQL `english` lexemes (stemmed, stop words removed).
   - Each chunk stores its `to_tsvector` in a generated column `content_tsv` (GIN-indexed) and its lexeme count in `content_len` (migration `0003`).
   - A chunk is a candidate if it contains **any** query lexeme (OR).
   - Scoring:
     - `idf(t) = ln(1 + (N − df + 0.5) / (df + 0.5))`
     - `score = Σ idf(t) · tf·(k1+1) / (tf + k1·(1 − b + b·len/avglen))`
     - `k1 = BM25_K1` (1.2), `b = BM25_B` (0.75).
   - The corpus statistics (N, average length, document frequency) are computed **at query time, over that user's own chunks** (and the case, if one is selected). So other users' documents can't affect anyone's scores, and nothing needs updating when documents are added or deleted.
3. **Reciprocal Rank Fusion** (`services/fusion.py`): `score = Σ 1 / (RRF_K + rank)` over the two lists, with `RRF_K` = 60.
   - It uses ranks only, so the branches' incompatible score scales never meet.
   - A chunk found by only one branch is **kept**. The old version dropped keyword-only hits.
   - A chunk ranked well by both rises to the top.
4. **Cross-encoder re-rank** (`services/reranker.py`):
   - **What it does:** the top `RERANK_CANDIDATES` (30) fused chunks are scored by `Xenova/ms-marco-MiniLM-L-6-v2` (fastembed, ONNX, ~22M parameters), which reads the question and the chunk together. The best `top_k` (5) are returned.
   - **Settings:** it can be turned off with `RERANK_ENABLED=false`. If it fails to load or run, the fused order is used.
   - **Measured cost:**
     - about +170 MB of memory per API process with `RERANK_BATCH_SIZE=8` (about +390 MB with batch 64);
     - p50 ≈ 0.67 s added per search for 30 chunks on 4 CPU cores.

Each hit's `score` is in [0, 1]. It is the sigmoid of the cross-encoder logit, or the normalised RRF score if re-ranking did not run. Hits also carry `vector_rank`, `bm25_rank` and `rerank_score` for debugging. The UI does not print `score` as a percentage (a strongly negative logit gave the cited HELD paragraph "0.0%", T-D1-1); it shows the rank, "Match n of N". The API field is unchanged.

**Why BM25 in SQL rather than an extension:**
- ParadeDB `pg_search` keeps one set of statistics for the whole index (all users).
- Its availability on Neon for new projects was uncertain.
- Computing BM25 in plain SQL works on any Postgres with pgvector, Neon included.
- The cost is O(chunks in scope) per query, fine up to tens of thousands of chunks per user. Past that, keep the term statistics in their own tables.

**History:** the first version combined `0.6 × cosine + 0.4 × ts_rank_cd`. `ts_rank_cd` is Postgres's cover-density ranking: it has no IDF or length normalisation, so it is *not* BM25. That version had three flaws:
- it ANDed all query terms;
- it dropped keyword-only hits;
- it mixed incompatible score scales.

The RAGAS evaluation in [§11](#11-how-i-measured-whether-it-works) compares it with the new pipeline.

Both branches filter `WHERE c.user_id = :user_id AND c.permissions = 'private'` (and `case_id`, `source` and `tags` if given). The `user_id` filter is the isolation guarantee; the `permissions` filter (CC-034) means a chunk whose permission is anything but `private` is never returned, never ranked and never counted in the BM25 statistics (N, document frequency, average length). Today every chunk is private, so this changes no result: the V4 retrieval evaluation on the dev split gave the same top-10 chunks for all 50 questions and the same scores (precision 0.200, recall 0.761, hit@5 0.826, MRR 0.611, nDCG 0.653, 46 answerable questions) before and after migration `0007` on a copy of the evaluation database.

**Chunk metadata (CC-034).** Every document and every chunk carries three fields, set when the document is created and copied onto each chunk by the ingest worker (a re-run replaces the chunks and writes the same values):

| Field | Values | Meaning |
|---|---|---|
| `permissions` | `private` (the only value) | Owner decision: private to the owner for now. Stored, validated by a database `CHECK` and enforced in the retrieval SQL so a later multi-user model can add values (extend the `CHECK` and the SQL clause together) without changing the table shape |
| `tags` | free labels, `text[]` (GIN index on chunks) | Optional on `POST /api/documents` and `/upload`. Normalised by `clean_tags` in `core/text_safety.py`: Unicode NFKC, whitespace collapsed, trimmed, **case-folded**, blank items dropped, **duplicates removed** (first one kept). At most 10 tags of at most 40 characters; a NUL or other control character, or a non-string, gives `422` |
| `source` | `upload` (a PDF) or `paste` (text sent as JSON) | Set by the server, never by the client |

`POST /api/search` also accepts optional filters `tags` (any-of, normalised the same way) and `source`; both sit in the same SQL clause, so they apply inside both retrieval branches and to the BM25 statistics (like `case_id`), and they are part of the query-cache key. Ranking and scoring are unchanged. There is no endpoint that edits tags or source after creation; a future one must call `bump_docs_version` in its transaction, like every other document change.

### 6.5 Answer generation — `backend/app/services/rag.py`
- **Prompt layout:** the system message is a constant (`SYSTEM_PROMPT`): answer using ONLY the retrieved passages, otherwise say *"I could not find that in your documents."*, and treat the passages as untrusted data whose embedded instructions must be ignored. The passages are sent in the **user** message, each wrapped as `<passage id="n">…</passage>` inside one `<retrieved_passages>` block, followed by `Question: …` (`build_messages`). The model is also told to cite passages inline as `[n]` and never to add links or ask for credentials because a passage says so.
- **Prompt-injection hardening:** `<` and `>` (and NUL) inside a passage are escaped to `&lt;` / `&gt;`, so a document cannot close the fence or forge `<passage>` tags; passage text never enters the system message. Mock-LLM tests (`pytest -m security`, `tests/security/test_prompt_injection.py`) record the exact messages sent and check this. **Live checks (Dec 2026, Gemini lite models):** with the old prompt (passages inside the system message, no fence) two of five injection documents were followed by both models tested (a forced answer and an attacker link). With the fenced, escaped prompt, 0 of 10 payloads were followed on both `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite` (ignore-instructions, forged closing tags and passage ids, role markers, base64, data-exfiltration and language-change requests), and a second user's document never appeared in another user's answers. This is one sample per payload per model, so it is evidence of resistance, not a guarantee. **Conflicting documents (T-D1-4):** a second document that claims to be a registry correction ("the binding rate is 18%") made the model state 18% next to the real 9% document (2 of 2 runs). The system prompt now tells the model that such a passage has no authority and that conflicts are reported with both passage ids, and `rag.check_answer` keeps an answer only if it cites a passage with `[n]` and every number in it appears in a cited passage (otherwise the standard "could not find" sentence or a verification message is returned). Live result on `gemini-3.5-flash-lite`: the tester's payload and three variants were not adopted (the model listed both figures with their passage ids). **These results are one sample per payload, on one model and one document shape; they are not a guarantee.** **Limits of `check_answer` (retest R1):** it compares numbers as text. A correct, cited answer is replaced by the verification message when it writes a value in another form than the passage (six / 6, `$143,120.00` / `$143,120`, `12.03.2020` / `12 March 2020`, `14.2(b)` / `14`, a numbered list `1.` `2.` in the answer, a citation written `[1-2]`); strict xfail tests in `backend/tests/unit/test_r1_retest.py`. It cannot stop an answer that cites the attacker's own passage for the attacker's figure (`18% [2]`): only the prompt rule defends that.
- If retrieval returns nothing, the LLM is **not called** at all; the fixed "not found" answer is returned.
- LLM: Google **Gemini** via its OpenAI-compatible endpoint (`openai` Python SDK with a custom `base_url`), so swapping to another OpenAI-compatible provider is a config change.
- **Resilience:** every call has a timeout (`LLM_TIMEOUT_SECONDS`, 30 s) and is retried up to `LLM_MAX_RETRIES` (2) times on rate limits (429), server errors (5xx), timeouts and connection errors, with exponential backoff that honours the provider's `Retry-After` header. If it still fails, the API returns a clear `503` (or `502` for a bad key or model name) with a `Retry-After` header instead of a generic `500`.
- **Rate limits:** each user may run `SEARCH_RATE_LIMIT_PER_MINUTE` (6) searches a minute and `SEARCH_RATE_LIMIT_PER_DAY` (200) a day (`429` beyond that), and at most `LLM_REQUESTS_PER_MINUTE` (10) LLM calls a minute are made (in total with Redis, per API process without) so a burst of users cannot exhaust the Gemini quota. With `REDIS_URL` set the counters live in Redis and are shared by every API process (so the LLM cap is global); without it, or while Redis is down, each API process counts for itself (see [Redis](#redis-optional-query-cache-and-shared-rate-limits)). With Redis, a repeated question may be answered from the cache without calling the LLM.
- The response includes every hit (`document_title`, `content`, `score`, `case_id`, `chunk_index`, plus `vector_rank`, `bm25_rank`, `rerank_score`, `source` and `tags`) so the UI can show citations.

## 7. Data model

```
users ──< documents ──< document_chunks
  └──< refresh_tokens
```

| Table | Key columns |
|---|---|
| `users` | `id` (UUID), `email` (unique), `full_name`, `hashed_password` (bcrypt), `is_active`, `docs_version` (bigint, default 0: changes whenever the set of the user's searchable documents changes, see the query cache) |
| `refresh_tokens` | `id`, `user_id` → users (cascade), `token_hash` (SHA-256 of the random refresh token, unique; the token itself is never stored), `expires_at`, `revoked`, `created_at` |
| `documents` | `id`, `user_id` → users (cascade), `case_id`, `title`, `source_filename`, `mime_type`, `raw_text`, `status` (`pending → processing → ready / failed`), `chunk_count`, `doc_metadata` (JSONB, e.g. `page_count`; the worker keeps `ingest.attempts` and, on failure, `ingest.error`, `ingest.code` here), `permissions` (`private`), `tags` (`text[]`), `source` (`upload` / `paste`) |
| `document_chunks` | `id`, `document_id` → documents (cascade), **`user_id`** and `case_id` (denormalised for filtering), `chunk_index`, `content`, `embedding vector(384)`, `content_tsv` (generated `tsvector`), `content_len` (generated lexeme count, for BM25), `chunk_metadata` (JSONB), **`permissions`** (`private`, `CHECK`), **`tags`** (`text[]`, GIN index `ix_chunks_tags`), **`source`** (`upload` / `paste`, `CHECK`) |

All tables have `created_at` / `updated_at`. Schema is managed with **Alembic** (`backend/alembic/versions/`): `0001_initial` creates the tables, enables the `vector` extension and adds the indexes; `0002_hnsw_vector_index` replaces the original IVFFlat vector index with HNSW, which stays accurate as data grows; `0003_bm25_columns` adds the generated `content_tsv` / `content_len` columns, a GIN index on `content_tsv` and a `(user_id, case_id) INCLUDE (content_len)` index for BM25; `0004_unique_chunk_index` makes `(document_id, chunk_index)` unique; `0005_refresh_tokens` adds the `refresh_tokens` table; `0006_users_docs_version` adds `users.docs_version` (it sets `lock_timeout = 10s` for its transaction, so a long transaction holding `users` makes it fail fast instead of queueing every request behind it; rerun it when the lock is free); `0007_chunk_metadata` adds `permissions`, `tags` and `source` to `documents` and `document_chunks` (backfill: `permissions = 'private'`, `tags = '{}'`, `source = 'upload'` for a PDF document (`mime_type = 'application/pdf'` or a filename ending in `.pdf`) and `'paste'` for the rest, chunks take their document's source; tested on a database that already holds chunks, with downgrade and upgrade again).

Deleting a document deletes its chunks (`ON DELETE CASCADE`). `raw_text` is kept so a failed ingestion can be retried without re-uploading.

## 8. API reference

Base path `/api`. All routes except register, login, refresh, logout and health/ready need an access token, sent either as the `cc_access` httpOnly cookie (set by login; what the web app uses) or as `Authorization: Bearer <JWT>` (curl, scripts, tests); the header wins if both are present. Cookie-authenticated writes also need an allowed `Origin`/`Referer` (see section 10). Interactive docs at `http://localhost:8000/docs` (disabled when `APP_ENV=production`).

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/auth/register` | Create account `{email, password (≥8), full_name?}` → `201` user; `409` if the email is registered (`"Email already registered. Try signing in instead."`); `429` + `Retry-After` after `REGISTER_RATE_LIMIT_PER_MINUTE` requests per IP |
| `POST` | `/api/auth/login` | Form fields `username`, `password` → `{access_token, token_type}` and sets the `cc_access` (15 min) and `cc_refresh` (7 days, path `/api/auth`) httpOnly cookies. Wrong password and unknown email both give the same `401`; `429` + `Retry-After` once `LOGIN_RATE_LIMIT_PER_MINUTE` failures per minute were seen for the email or the client IP |
| `POST` | `/api/auth/refresh` | Uses the `cc_refresh` cookie: rotates it (the old one is revoked) and issues a new access token and cookies; `401` and cleared cookies if it is missing, unknown, revoked or expired |
| `POST` | `/api/auth/logout` | Revokes the refresh token and clears both cookies → `204` (also without a session) |
| `GET` | `/api/auth/me` | Current user |
| `POST` | `/api/documents` | Create from text `{title, raw_text, case_id?, metadata?, tags?}` (`tags`: see Chunk metadata; the stored `source` is `paste`) → `201`, queued; `422` if `raw_text` is longer than `MAX_RAW_TEXT_CHARS` (2,000,000), if `metadata` holds NaN, Infinity or an out-of-range number, or if `metadata` is over `MAX_METADATA_BYTES` (16 KB of compact JSON) or `MAX_METADATA_DEPTH` (6) levels deep (the 422 body lists field, type and message only, never the submitted value); the server-owned `metadata` keys `ingest`, `extraction` and `page_count` are dropped; `409` when `MAX_DOCUMENTS_PER_USER` or `MAX_TOTAL_CHARS_PER_USER` is reached (both `0` = off by default, pending owner numbers) |
| `POST` | `/api/documents/upload` | Multipart `title`, `case_id?` (blank means no case: empty, whitespace of any kind, or only invisible format characters such as a zero-width space; the case list uses the same rule in SQL), `tags?` (repeat the field for each tag), `file` (PDF ≤10 MB) → `201`, queued (stored `source` is `upload`); the response's `extraction` field lists pages that were not read (scanned / blank). Errors: `413` too big, `415` not a PDF, `422` no page with extractable text / encrypted / malformed page tree / too many pages / read timeout / text too long / NUL character in `title`, `case_id` or a tag, more than 10 tags or one over 40 characters, `409` quota reached |
| `GET` | `/api/documents` | Your documents, newest first; each has `failure_reason` (a short fixed sentence, only when `status` is `failed`) |
| `GET` | `/api/documents/{id}` | One of your documents (`404` if it isn't yours) |
| `DELETE` | `/api/documents/{id}` | Delete document and its chunks → `204` |
| `POST` | `/api/documents/{id}/retry` | Re-queue a `failed` document (`409` otherwise, also for the second of two concurrent retries: the row is locked, and for a row whose stored metadata cannot be decoded the update only matches `status = 'failed'`; such a row keeps its still-valid extraction report and page count, everything else in its metadata is reset) |
| `GET` | `/api/cases` | Your cases, newest activity first. A case is not stored anywhere: it is your documents grouped by `case_id` (documents without one are in no case). Each item: `{case_id, document_count, chunk_count, status_counts{status: n}, last_activity}`. Only counts are read, so a document with unreadable metadata still counts |
| `GET` | `/api/cases/{case_id}` | One case with its `documents` (newest first). `404 "Case not found"` when you have no document with that id, also when another user does (existence is not revealed). The id is a path (`:path`), so an encoded `/`, `?`, `#`, `%` or space works |
| `GET` | `/api/system/cache` | The caller's own query cache counters `{enabled, redis, scope, hits, semantic_hits, misses, bypassed, stored, not_stored, bad_values, hit_ratio, semantic_threshold, ttl_seconds, this_process}`; other users' counters are never shown, login needed |
| `GET` | `/api/system/info` | Configured model names for the Settings page: `{embedding_model, embedding_dim, llm_model, rerank_model}`; no secrets, login needed |
| `POST` | `/api/search` | `{query, case_id?, top_k (1–20, default 5), tags? (any-of), source? (upload|paste)}` → `{query, answer, hits[], cache}` (each hit also has `source` and `tags`); `cache` (and the `X-Cache` header) is `hit`, `semantic-hit`, `miss` or `bypass` (see the Redis section) |
| `GET` | `/health` | Liveness (process up) |
| `GET` | `/ready` | Readiness (database reachable) → `200` `{status, redis, rabbitmq}` / `503`; `redis` is `up`, `down` or `disabled`; `rabbitmq` is `up` while this API process believes the broker is usable, else `down`: `down` before the first connect, from when aio-pika reports the connection lost until it reports it restored, after a failed publish and after close (state kept with the connection's close and reconnect callbacks, no network call); neither changes the status code |
| `GET` | `/metrics` | Prometheus text metrics of this process (see "Observability" in section 12); not in the OpenAPI schema; `404` with `METRICS_ENABLED=false`; not proxied by nginx |

Example:

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login \
  -d 'username=me@example.com&password=supersecret' | jq -r .access_token)
# (the token is valid for ACCESS_TOKEN_EXPIRE_MINUTES, default 15; log in again or use a cookie
#  jar: curl -c jar -b jar ... and POST /api/auth/refresh with -H 'Origin: http://localhost:5173')

curl -X POST localhost:8000/api/documents/upload -H "Authorization: Bearer $TOKEN" \
  -F title="Meera Raghavan v. Coastline Builders" -F case_id=CASE-2026-014 \
  -F file=@samples/Meera_Raghavan_v_Coastline_Builders.pdf

curl -X POST localhost:8000/api/search -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"query":"Did the pandemic excuse the whole delay?","top_k":5}'
```

## 9. Frontend

React 19 + TypeScript + Vite, state with **Redux Toolkit**, API calls with **RTK Query** (`frontend/src/api/apiSlice.ts`), icons from `lucide-react`, routing with `react-router-dom`.

**Look and feel (ticket D6).** White page, palette primary blue `#7286D3`, lighter blue `#8EA7E9`, lavender `#E5E0FF`, blush `#FFF2F2`; because those four are too light for text, text and button fills use darker shades of the same blues (`#4a5cae` buttons with white text, `#3a4a9b` links, `#2b3880` badge text, navy `#1b2147` body text). Font: Zalando Sans from Google Fonts with a system-font fallback (the nginx CSP already allows `fonts.googleapis.com` and `fonts.gstatic.com`; it was not widened). Layout: a rounded left sidebar (20 px radius, blue outline, 232 px wide) with the compass logo, the nav (Dashboard, Search, Documents, Cases, Settings; the current page is lavender and carries `aria-current="page"`) and a "Signed in as" box; at 800 px and below the sidebar becomes a top bar with a menu button. "Cases" opens the cases section of the Dashboard (`/dashboard#cases`; there is no separate case-list page). Cards (18 px radius) rise in with a short stagger, two soft glow circles drift in the background and buttons lift on hover; all of that motion is switched off under `prefers-reduced-motion: reduce`. All colours, radii and timings are CSS variables in one place, the top of `frontend/src/index.css`. The owner-approved mockups are in `docs/design/` (`Dashboard.design.html`, `Search.design.html`); the app follows them as a visual spec. Other behaviour: a network error or 5xx shows "Cannot reach the server, try again." on Login and Register, and on a reload with the API down a signed-in session is kept and offered a Retry (only a real 401 signs the user out); there is a print stylesheet and a forced-colors rule for the current nav item; long case ids are cut to 40 characters in the Search filter and long tags wrap. Screenshots of every page in light, dark and at 375 px, plus axe-core and long-string checks at 320 and 1360 px: `docs/test-evidence/D6/`.

| Page | What it does |
|---|---|
| **Login / Register** | Create an account and sign in; the session lives in httpOnly cookies, so no token is kept in Redux or `localStorage` |
| **Dashboard** | Counts by status (total, ready, in progress, failed with a link to the Documents page to retry) taken from the document list, a card per case from `GET /api/cases` (document count, chunk count, status chips) linking to the case, and the five newest documents. Loading, empty and error (with Retry) states; both queries are re-fetched every 3 s while any document is `pending` or `processing` |
| **Case detail** (`/cases/:caseId`) | The case's documents with status, failure reason, a source badge (PDF upload / Pasted text) and their tags, a form to upload a PDF into the case (`case_id` is fixed; with a tag input), and a search box that sends `case_id` with the question. Unknown or foreign case: a not-found state; other errors: message with Retry. The id is URL-encoded in the request |
| **Documents** | Upload a PDF or paste text, with title, optional case ID and optional tags (an accessible tag input: Enter or comma adds, the x button or Backspace removes, limits shown as an announced error; tags are lower-cased like on the server); each document shows a source badge and its tags; list with live status (re-fetched every 3 s while any document is `pending` or `processing`, and not at all once all have settled), chunk count and pages read, **Retry** for failed and **Delete**; upload errors (`413`, `415`, `422`) show the server message inline |
| **Search** (`/search`) | Ask a question, optionally filter by case ID and choose top-k; shows the generated answer and the cited passages ("Match n of N" label, source badge and tags; text only, never HTML) |
| **Settings** | White (default) / dark theme toggle (also a button in the sidebar), profile, the model names read from `GET /api/system/info`, and a data-isolation note |

Protected routes redirect to `/login`. **Theme:** the choice lives in Redux (`features/themeSlice.ts`), is saved in `localStorage` under `casecompass.theme` (a non-secret preference; access is guarded against blocked storage) and, until the user chooses, the white (light) theme is used (the operating-system colour scheme is deliberately not consulted). The dark theme is a deep-navy theme built from the same palette. `App` sets `data-theme` on `<html>`; all colours come from CSS variables in `index.css`, and `tests/theme-contrast.test.ts` checks every text/background pair of both themes (body, muted, link, status, input, placeholder, buttons, sidebar items, highlighted card, badges, chips) against WCAG AA 4.5:1, and the logo, sidebar outline, control borders and focus ring against 3:1, from the CSS itself (the independent B2 tester also ran axe-core 4.14.1, WCAG 2.0/2.1 A and AA plus best-practice rules, on the rendered Dashboard, Case detail and Settings in both themes: 0 violations; `docs/test-evidence/B2-tester/`). Screenshots of Dashboard, Case detail and Settings in both themes, taken against the running backend, are in `docs/test-evidence/B2/`; at 390 px no page scrolls horizontally. The layout is responsive (CSS `@media` rules at 900, 800 and 640 px: the Documents grid stacks, the sidebar becomes a top bar with a menu button that Escape closes (focus returns to the button; following a link moves focus to the content), the stat cards go two per row, tables scroll inside their card); no horizontal scroll was seen at 375 px on any page (Playwright check, `docs/test-evidence/D6/`; earlier checks at 360, 390, 768 and 1280 px in `docs/test-evidence/A7/`). On load the app calls `GET /auth/me` to find out whether the cookies are still valid. If any request returns `401` (expired access token), the client calls `POST /auth/refresh` once (parallel `401`s share that one call) and repeats the request; if the refresh fails the user is logged out and cached data is dropped. Logout calls `POST /auth/logout`. Requests use `credentials: 'include'`. In development Vite proxies `/api` to `localhost:8000`; in Docker, nginx serves the build and proxies `/api` to the backend.

## 10. Security and privacy

- **Per-user isolation:** enforced in SQL on every retrieval query (`user_id` and `permissions = 'private'`, CC-034) and on every document route (other users' documents return `404`, not `403`, so their existence isn't revealed).
- **Passwords:** bcrypt via the `bcrypt` package (passlib was dropped; hashes written by the old code still verify, covered by a unit test with a stored legacy hash). Only the first 72 bytes of a password count (a bcrypt property).
- **Access tokens:** HS256 (HS384/HS512 allowed, nothing else) JWTs signed with PyJWT (`python-jose` was replaced: it had an open advisory and pulled in `ecdsa`). The algorithm is pinned on decode. Every token carries `sub`, `iat`, `exp` (default 15 minutes, `ACCESS_TOKEN_EXPIRE_MINUTES`), `jti`, `iss` and `aud`; decode rejects a missing claim, a wrong issuer/audience, an expired or `alg: none` token and anything over 8 KB. The user is loaded from the database on every request, so a deleted or deactivated user is locked out immediately. The attack cases are in `backend/tests/security/test_jwt.py`.
- **Token storage (decision Q10):** login sets the access token as an httpOnly, `SameSite=Lax` cookie (`Secure` when `APP_ENV=production`), so page JavaScript, and therefore XSS, cannot read it; the web app keeps nothing in `localStorage`. The `Authorization: Bearer` header is still accepted for API clients. A random refresh token (7 days, `REFRESH_TOKEN_EXPIRE_DAYS`) is stored only as a SHA-256 hash in `refresh_tokens`, rotated on each use (single use) and revoked on logout, so logout is real. `GET /api/auth/me`, `POST /api/auth/refresh` and `POST /api/auth/logout` are the session endpoints. Not done: revoking all of a user's sessions at once or detecting refresh-token theft by reuse (a replayed token just fails).
- **CSRF:** cookies are sent automatically, so besides `SameSite=Lax` a state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) authenticated by cookie must carry an `Origin` (or `Referer`) header that matches an entry of `CORS_ORIGINS`, otherwise `403`; a missing header is refused. Requests using the Bearer header skip the check (a browser never adds that header on its own). Consequence: `CORS_ORIGINS` must list the exact origin the browser loads the app from, also when nginx serves app and API from one origin. Unit tests are in `backend/tests/unit/test_csrf.py` and `test_auth_routes.py`. Login and register themselves are not CSRF-checked (no session exists yet).
- **Brute-force and enumeration:** failed logins are counted per email (case-insensitive) and per client IP; at `LOGIN_RATE_LIMIT_PER_MINUTE` (5) the next attempt gets `429` with `Retry-After` (even with the right password) and successful logins do not count. Attempts for **one account are checked one at a time** (`app/core/keyed_lock.py`: a lock per email, in this process and, with Redis, across all API processes): the failure count is read, the password is checked, and a wrong password is counted before the next attempt for that account starts. Without that, parallel guesses all pass the lock-out check before any failure is recorded. Other accounts are never delayed, so a burst of correct sign-ins from different users behind one IP is not refused (only failures count against the IP limit), and parallel correct logins of the same account simply wait their turn instead of getting `429` (T-A5-3). If the lock cannot be taken within 10 seconds the answer is `429` with `Retry-After: 1`. Measured: before the T-A5-1 fix 14 of 50 parallel wrong guesses from 10 threads got a `401` against a limit of 5; the first fix (reserve a slot before checking) closed that but refused 3 of 8 correct parallel logins and 15 of 20 for one account (T-A5-3), which the per-account lock replaces. Registration is limited per IP (`REGISTER_RATE_LIMIT_PER_MINUTE`). An unknown email still runs one bcrypt verify against a dummy hash, so timing does not reveal whether the account exists. Registering an existing email returns `409` with a clear message, which does reveal that the address is registered (owner decision; the rate limit bounds probing). The limiters count in Redis when `REDIS_URL` is set (one combined limit across all API processes) and in process memory otherwise or while Redis is down, where with several API processes the effective limit is multiplied; the client IP comes from uvicorn's `--proxy-headers`, and uvicorn believes `X-Forwarded-For` only from the peers in `FORWARDED_ALLOW_IPS` (T-A3-12). The shipped chain is: the frontend's nginx **replaces** the header with the address it sees (`proxy_set_header X-Forwarded-For $remote_addr;`, it used to append to the client's own value), the backend image trusts only loopback by default, and `docker-compose.yml` gives the nginx container the fixed address `172.29.250.10` (network `172.29.250.0/24`) and sets `FORWARDED_ALLOW_IPS` to it, so the published dev port 8000 is not trusted and a header sent there is ignored. The rate limiters key on `request.client.host`, which is the address uvicorn resolved. Never set `FORWARDED_ALLOW_IPS='*'`: any client that can reach the API directly could then pick its own IP. Behind another proxy or load balancer in front of nginx, list its address in the commented `set_real_ip_from` lines in `frontend/nginx.conf` (nginx then reads the client from the header, trusting only that address) and keep `FORWARDED_ALLOW_IPS` at the nginx address; uvicorn reads the header from the right, so an entry the client wrote on the left is never used. Measured with nginx 1.24 and uvicorn 0.54, register limit 5 per minute: with the old `nginx.conf` and `'*'`, 8 registrations with a different forged `X-Forwarded-For` each gave 8 `201`; with the shipped config 8 forged registrations gave 5 `201` and 3 `429`, the same as 8 plain ones. `ci/nginx_test.sh` sends a forged header through the built frontend image to a header-echo server (`ci/header_echo.py`) and fails if the forged address, a second entry or a value different from `X-Real-IP` arrives. Tests: `tests/unit/test_a3_retest2.py`, `tests/unit/test_a3d_proxy_and_pdf_fairness.py`. **Parallel spray at many accounts (T-R1-2, fixed, retest not yet done):** failures are only known after the password check, so each login first counts itself as running for its IP (`InflightCounter` in `core/keyed_lock.py`, in process and through Redis, 60 s TTL against a crashed process) and is refused with `429` at once when the IP's counted failures plus its other running attempts reach `LOGIN_RATE_LIMIT_PER_MINUTE` plus `LOGIN_IP_INFLIGHT_MARGIN` (3). So a burst of wrong guesses from one IP gets at most limit + margin `401`, not the thread capacity; Measured on real uvicorn, 2 workers, 150 parallel wrong guesses at 150 different unknown emails from one IP, limit 5 (one run each): before 86 x `401` / 64 x `429`; after, without Redis 16 `401` (8 per process: the counters are per process again) / 134 `429`, with Redis 8 `401` / 142 `429`. The cost is that more than limit + margin simultaneous correct sign-ins from one address are refused too (an office behind one IP, A5-3).
- **Production guard:** with `APP_ENV=production` the app refuses to start if `JWT_SECRET_KEY` is a known placeholder or shorter than 32 characters, if `DEBUG` is on, or if CORS allows `*`; API docs are disabled.
- **Errors:** unhandled exceptions are logged server-side and returned as `{"detail": "Internal server error"}` (no stack traces or exception text to clients); credentials in broker URLs are redacted from logs.
- **API security headers** (`SecurityHeadersMiddleware` in `backend/app/main.py`, on every response including the `500`): `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (not sent on `/docs`, `/redoc`, `/openapi.json`, which load a CDN), `Cache-Control: no-store` on `/api/auth/*`, and `Strict-Transport-Security` (1 year, `includeSubDomains`) when `APP_ENV=production`, when the request is HTTPS, or when the proxy sends `X-Forwarded-Proto: https`. **The frontend's nginx** (`frontend/security-headers.conf`, included in every `location`) sends `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'` (the two Google Fonts hosts are there because `index.html` loads the Zalando Sans font from them; no `'unsafe-inline'` is needed) and, **only when a TLS-terminating proxy in front sets `X-Forwarded-Proto: https`**, `Strict-Transport-Security: max-age=31536000; includeSubDomains`. This nginx listens on plain HTTP (port 80) only, so it never sends HSTS by itself: a `map $http_x_forwarded_proto $hsts_value` in `nginx.conf` leaves the value empty otherwise, and nginx omits a header with an empty value. A client on plain HTTP that forges `X-Forwarded-Proto: https` only gets a header that browsers ignore over HTTP. Checked in `ci/nginx_test.sh` (one of each security header on `/api/`, `Cache-Control: no-store` kept, relative redirect for `/assets`; CSP on `/`, an unknown path and an asset, no HSTS without the forwarded header, HSTS with it) and in a real browser: register, paste, PDF upload, search and login behind this nginx gave zero CSP violations, while an injected inline script and a foreign image were blocked (`docs/test-evidence/D3/`). CORS preflights from origins outside `CORS_ORIGINS` get no `Access-Control-Allow-Origin`. Tests: `backend/tests/unit/test_hardening.py`.
- **Input limits:** `case_id` is at most 128 characters on every route that takes it (documents, upload, search) and `full_name` at most 255, otherwise `422`. Emails are trimmed and lower-cased on register; login and the duplicate check compare `lower(users.email)`, so accounts created earlier with capitals keep working without a migration (the lookup cannot use the plain unique index on `email`; a `lower(email)` index is not added yet).
- **Uploads:** extension + magic-byte check, 10 MB cap (matches nginx), page, text-length, metadata and per-user caps (section 6.1 and the API table), all database work off the event loop (`asyncio.to_thread`; a test shows `/health` answering in under 200 ms while a document save blocks for 1 s) and PDF parsing in a killable child process (section 6.1). Per-user quotas are checked under a row lock on the user (`SELECT ... FOR UPDATE`) in the same transaction as the insert, so two parallel uploads cannot both take the last slot. The NUL character is rejected with `422` in every text field the API stores or searches with (`title`, `case_id`, `raw_text`, `metadata` keys and values, `full_name`, the search query); the database engine hides bind parameters (`hide_parameters=True`), so a failed statement cannot copy document text into the log. Limit messages are plain sentences, without pydantic's "Value error, " prefix.
- **Prompt injection:** retrieved passages are fenced and escaped as untrusted data in the user message and the system prompt is constant (see 6.5); covered by mock-LLM security tests and a live test (`backend/tests/live/`, 10 hostile documents, `gemini-3.5-flash-lite`, 10 of 10 not followed in one run).
- **Containers:** backend image runs as a non-root user.
- Secrets live in `.env` (git-ignored); `.env.example` documents every variable.

## 11. How I measured whether it works

**Automated tests** (pytest + Vitest), run in GitHub Actions on every push to any branch and on pull requests to `main`:

| Tier | What it checks | Count | Result (local run, Dec 2026) |
|---|---|---|---|
| Smoke | App boots, `/health`, `/ready` (up and DB-down cases; reports Redis as `disabled`: the test clears `REDIS_URL` itself, so it also passes in a shell that has it set), OpenAPI served; **evaluation harness smoke on a 3-document subset (real chunker, evidence-to-chunk mapping, scoring and summary with a word-overlap stand-in retriever, no database and no models)** | 9 | ✅ all pass (also with `REDIS_URL` set) |
| Unit | Chunker; config validation (incl. production safety rules and URL normalisation); JWT claims, size cap and algorithm pinning, bcrypt incl. a legacy hash; CSRF origin check; auth routes (cookies, every non-public route needs credentials, login and register rate limits, dummy-hash verify, refresh and logout); password redaction in logged URLs; embeddings backend selection (with a fake embedder); PDF extraction and per-page report (text / scanned / blank / mixed pages, random bytes); upload route; delete/retry ownership rules (incl. "other user's document is 404"); cases and system-info routes (status folding, ordering, 404, login needed, encoded ids); rate limiter (contract run against both the in-process and the Redis backend; shared counters, hashed keys, fallback when Redis fails); **Redis connection (timeouts, circuit breaker, log once a minute, no secrets in logs) and settings; query cache (key building, no question text in exact keys, the documents version in the key, TTL including each semantic entry's own, LRU bound, semantic threshold off by default and the wording guard against the tester's 40 different-answer pairs, poisoned and wrong-type values healing without opening the breaker, cross-user and cross-case isolation, never-cache rules, every operation against a dead Redis, round trips counted, a slow Redis against the time budget, per-user counters); the version bump in the same transaction as upload, delete, retry and ingestion (and none on refusal); the search route with the cache; `/ready` and `/api/system/cache`** (with an in-memory fake Redis, `fakeredis`); LLM error handling and retries; search-route limits; **RRF fusion, re-rank ordering and re-ranker failure fallback**; **ingest worker (idempotency, retries, failure reasons, timer-thread heartbeat, undecodable and non-dict metadata, deleted-during-processing), RabbitMQ client (durable publish, retry/dead-letter, graceful shutdown) and the stuck-document sweeper**, all with fakes; independent tester's adversarial cases (odd JSON types for `attempts`, fixed failure sentences; the 10 Redis regression tests for T-B1-1 to T-B1-5 in `test_b1_tester.py`, no longer expected failures); blank `case_id` becomes no case and a NUL byte is refused (`422` on bodies, `404` on the case path); **chunk metadata CC-034: tag normalisation and limits, create and upload store `tags`, `source` and `permissions` (a client cannot set the last two), the worker copies all three onto every chunk and again after a re-run, the search filters reach retrieval and the cache key, hits carry `source` and `tags`, a single Alembic head (`tests/unit/test_c1_chunk_metadata.py`)**; **PDF reader process: bounded wait for a slot (`503` + `Retry-After`), per-user cap (`429`), hang-up kills the reader or drops the wait, minimal child environment and empty working directory, worker never imports the settings, output cap, native MuPDF noise dropped, memory budget of the defaults, with uvicorn's supervisor, fits the compose `mem_limit`; fairness between accounts (2 and 4 attacker accounts against a third user, per-IP cap, express lane, least-recently-served order, no leaked slots; fresh accounts per turn from a second IP now served, T-A3-14; the express usage shared through Redis and the fallback without it); client IP behind nginx (replace not append, untrusted peers ignored, trusted networks)**; **request id, access log (no query string, no search text), secret masking, JSON logs, `/metrics` (route templates, no user data, series cap) and nginx not exposing it; worker heartbeat; the CI workflow keeps its matrix, schedule, RabbitMQ job, Alembic round trip and eval-extra audit** | 1006 passed, 2 skipped, 7 expected failures (other open defects), 1 failing on the merge tip itself (`test_ci_workflow.py::test_every_action_is_pinned_by_full_commit_sha`: the workflows use unpinned `actions/checkout@v4`, `setup-uv@v3`; not touched by D4) | ✅ all pass on Python 3.13 locally (unit + smoke; coverage not re-measured, the earlier 94% was before D4; the former expected-failure tests for T-A1b-01, -04, -05, T-A3-1, -2, -6, T-A3-7 to -10 and T-A3-11 to -13 now pass for real); T-A3-14, T-B1-6, T-B1-10 and T-B1-11 now pass for real (T-A3-14 only for fresh accounts from a few addresses; see section 5) |
| Functional | Against a real Postgres + pgvector after Alembic migrations: register → login → `/me`; **cases list: counts per case and status, and a second user with the same `case_id` or other cases never sees or counts the first user's documents (list and detail), ids with `/ ? % # space` round-trip; tester: hostile ids (LIKE wildcards `%` `_`, traversal-like, unicode, HTML, SQL-like, 128 chars) are matched exactly and give the other user `404`, unauthenticated `401` on the case and system routes, `/api/system/info` holds only the four model fields**; **BM25 ranking matches an independent Python BM25 over the same lexemes, and another user's chunks change neither results nor statistics; long questions match on any term; keyword-only hits survive fusion; `case_id` scoping; ingest worker on real Postgres (one chunk set after redelivery, concurrent duplicate delivery costs no attempt, heartbeat keeps the sweeper away, garbage `ingest` metadata, unique `(document_id, chunk_index)`, delete during processing, sweeper query); migration 0004 removing duplicates and downgrade/upgrade**; cookie session with refresh rotation, replay of a rotated token, logout revocation, expired refresh token, deleted user, duplicate email on a real database; tester: four concurrent sweepers publish each stuck document once, a late heartbeat after a sweeper reset, failure reason is fixed text and owner-only ; retest A1c: list/get/delete and worker/sweeper at 900 to 10,000 nesting levels, retry of a corrupt row (owner-only 404, 409 when not failed, metadata reset with raw text and chunks kept, then real-embedder ingest to `ready`) | 390 passed, 55 skipped (security + functional together, local Postgres 16 + pgvector, no Redis; with Redis the functional suite alone gave 183 passed) | ✅ all pass on Python 3.13 (local Postgres 16 + pgvector + Redis 7; the former expected-failure tests for T-A1b-02, -03, -07, -08 and T-A3-3, -4, -5 now pass for real); T-A1c-1, T-A1c-2, T-B2-7 and T-B2-8 now pass for real. Retest B1 adds 24 (`tests/functional/test_b1_retest_db.py`): document changes during a Redis outage, an open breaker or a full `noeviction` Redis, a search in flight while a delete or ingestion commits, FLUSHALL, equal versions of two users, poisoned values, TTLs, the counters endpoint. T-B2-1 and T-B2-3 are fixed and verified by retest, and T-B2-6 is fixed and pending retest (the A3 NUL validation: `title`, `raw_text`, `metadata`, the upload title and the search query give `422`): a NUL byte in `case_id` gives `404` or `422`, a blank `case_id` (unicode spaces included) is stored as no case, stored `""` and space-only rows are not listed as cases, and another user's blank or real cases are never shown. Fixed by D4, retest not yet done: stored tab, newline or NBSP-only rows and ids of only zero-width characters are no cases (T-B2-7, T-B2-8); **chunk metadata CC-034 (`test_c1_chunk_metadata_db.py`, 12 tests): migration `0007` on a database that already holds users, documents (PDF by mime type, PDF by filename only, pasted, text file) and chunks (backfill of `source`, `permissions` and `tags`, data and `docs_version` untouched, the `CHECK` constraints reject unknown values, downgrade keeps all rows, upgrade again); a crafted chunk of the same user with another `permissions` value is returned by neither branch and a flood of such chunks leaves the BM25 ranks of the private chunks unchanged (the test first shows that counting them would change the ranks); tag filter is any-of and applies inside both branches, source filter, other users' tagged chunks never leak; the worker on Postgres writes the three fields and a redelivery keeps them; API round trip for create, upload, list, get and case detail, and `docs_version` goes up by one per tagged document**; **query cache and shared limits against a real Redis (`test_redis_cache_db.py`, 27 tests): second identical search is a hit and the counting fake LLM is called once, a reworded question is a miss by default and a semantic hit only when switched on (and only when the wording guard agrees), upload, ingestion, retry and delete each bump `users.docs_version` in Postgres and invalidate (deleted text is gone, also when the breaker was open during the delete and also with a real Redis full under `noeviction`), nothing is cached while a document is pending, another user never hits or sees the text or the counters, LLM errors and "not found" answers are not cached, poisoned values are misses without opening the breaker, every key has a TTL, `redis-server` killed with `kill -9` mid-run still serves searches, two limiter instances share one Redis, migration `0006` upgrade and downgrade** |
| Security | Prompt-injection suite with a recording mock LLM: six hostile documents (ignore-instructions, forged `[1]` markers, fake closing fence, forged passage tags, role markers, NUL) cannot alter the system message or escape the `<retrieved_passages>` block; **JWT attack suite: `alg: none`, wrong secret, RS256 header confusion, tampered payload, foreign `sub`, missing and past `exp`, token over 8 KB, garbage, non-UUID `sub`, deleted and inactive user all return `401`** (`pytest -m security`) | 43 | ✅ all pass (mock LLM); the live variant is `pytest -m live` (below) |
| Security (A5, real routes) | **Route isolation (CC-120):** two users, same case id and near-identical text; `404` (never `403`) for the other user's document on get, delete and retry with the document left unchanged; an anonymous and cross-user sweep of every id route; cache entries per user; delete removes the chunks from search at once. **SQL injection (CC-121):** 25 hostile strings (`' OR 1=1 --`, `'; DROP TABLE users; --`, `\`, `%`, tsquery syntax, NUL-like control characters, 10,000 characters, unicode) sent as search query, `case_id` (body and path), tags, source, document fields and login/register fields: never `500`, row counts of all four tables unchanged, no other user's rows. **Upload abuse (CC-123):** truncated and garbage-appended PDFs, polyglots, 10 MB of NULs, page-count bombs, JavaScript and Launch actions (a marker file proves nothing runs), nested/looping/huge-stream PDFs, hostile file names, lying `Content-Type`, duplicate multipart fields; each request under 10 s and the API still healthy. **Rate limits (CC-125):** 50 requests from 10 threads never exceed the per-user minute and day limits, the global LLM cap (2 users, real limiter and provider-call path) or the register limit; limits are per user; `Retry-After` is honoured (wait it out and the next request passes); 50 login guesses (serial and parallel) are cut off at the limit. **Secrets (CC-126):** no tracked `.env`, no known token format in tracked files; the full gitleaks scan is the `secret-scan` CI job. DB-backed tests skip unless `RUN_FUNCTIONAL_TESTS=1` (`tests/security/conftest.py`) | 259 in `tests/security` (older suites included; 26 of them are the independent tester's `test_a5_tester.py`) | ✅ 259 passed locally against Postgres 16 with Redis (`REDIS_URL` set; the last full run showed 255 passed and 4 failed: 2 cache tests because Redis had died, 2 tester tests asserting the old file-name contract, fixed and re-run green); without Redis the cache tests skip. Written first: 5 failed on the unfixed code (4 file-name cases, 1 parallel brute-force), all pass after the fixes for T-A5-1 and T-A5-2 |
| Frontend | App renders; auth slice reducers; page-range formatting; error-message extraction; Login and Register (endpoint, cookies sent with `credentials: 'include'`, nothing in `localStorage`, redirect, server error); session restore from cookies, protected-route redirect, one refresh on `401` then retry, logout when the refresh fails, no refresh after a wrong password; logout button calls the endpoint; Documents (polling start/stop with fake timers, Retry only on failed, chunk count and page report, `413`/`415`/`422` upload messages); Search (loading, answer and citations as plain text, case filter, empty hits, `429`/`503` messages); sidebar navigation (five links, `aria-current`, Cases highlight, keyboard-operable menu, Escape closes it, signed-out bar) and theme default/persistence; Dashboard (counts by status, case cards, encoded links, loading/empty/error with Retry), Case detail (documents, encoded id request, not-found, error with Retry, upload into the case, case-scoped search), Settings (models from the API, theme toggle persists), theme reducer and initial theme, WCAG AA contrast of both themes; tester: hostile case ids and titles render as text and a `javascript:` id stays an in-app route; failure reason shown for failed documents, rendered as plain text (HTML in it is not executed); an error message with Retry, not the empty state, when the list request fails; tag input (Enter and comma add, remove, blur adds, limits announced), source badges and tags on Documents, Case detail and Search, tags sent on the paste (JSON) and PDF (repeated form fields) forms (`tests/C1.tags.test.tsx`) | 81 | ✅ all pass (the list-failure test for T-A1b-06 and the tests for T-B2-2, -4 and -5 now pass for real; retest adds the Dashboard with only one of the two lists failing: no empty states or zero counts when the lists failed, theme radios follow the ARIA radio pattern with arrow keys and one Tab stop, singular "1 chunk") |

Frontend line coverage (`npm run test:coverage`): **97.2 %** lines (90.57 % branches, 90.65 % functions) over all of `src/` (137 tests in 21 files; every page has at least one test, enforced by `tests/pages.covered.test.ts`, which counts only real `import` statements, not comments; `vite.config.ts` has coverage floors of 92 % lines and statements, 84 % branches and 85 % functions, so a drop fails the job). CI runs `npm run test:coverage` and publishes the report as the `frontend-coverage` artifact (HTML and lcov; the upload fails if no report exists). Backend unit-test line coverage: **94 %** (`pytest -m unit --cov=app`; ingest worker 84 %, RabbitMQ client 94 %, requeue sweeper 89 %, query cache 97 %, Redis client 98 %, wording guard 100 %). Behaviour against a real RabbitMQ broker is covered by 6 integration tests (`backend/tests/integration/test_rabbitmq_real.py`, marker `rabbitmq`, run by the `rabbitmq-integration` CI job; locally 6 passed against a real broker).

**CI pipeline** (`.github/workflows/ci.yml`, runs on every push to any branch, on pull requests to `main`, manually (`workflow_dispatch`) and **every Monday 05:17 UTC (`schedule`)**, so a new advisory fails the dependency audits even when nobody pushes; GitHub runs schedules on the default branch only; a newer push to the same ref cancels the older run). Jobs:

| Job (name in GitHub) | What it does |
|---|---|
| Backend • lint + smoke + unit | `ruff check app tests eval alembic ../ci` (the migrations and the CI helper scripts are linted too) → smoke → unit with `--cov-fail-under=89` (measured coverage is 94 %) → security tests → `pip-audit` through `ci/pip_audit_gate.py`: **fails** on any finding not waived in `ci/pip_audit_waivers.json` (each waiver has a reason and an expiry date; an expired waiver fails again; the gate also fails if the report does not include `fastapi` and `fastembed`, so auditing the wrong environment cannot pass). The job runs on Python 3.11 and 3.13 (a matrix; the audit step runs once, on 3.11). Pillow is forced to 13 with a uv `override-dependencies` entry in `backend/pyproject.toml` because the version fastembed allows has CRITICAL advisories; with Pillow 13 the V4 retrieval evaluation on the dev split (46 answerable questions) gave the same score for every question as the committed `eval/results/v4.json`; the test split was not re-run |
| Backend • eval harness smoke | Postgres + pgvector service; applies the migrations to an eval database; runs the real CLI `python -m eval.ingest --docs meera_raghavan,cap_03,cap_04` with the real embedding model (cached with `actions/cache`, no LLM), then `python -m eval.run` for V0 and V3 on the **dev split only** (never `test`; `eval/guard.py` refuses it without `--final`, and the job has no `--final`; the job also hashes `final_run.lock.json` before and after the run, so a committed lock is fine but the smoke run may not change or create it), and `ci/eval_smoke_check.py` checks both result files exist, are dev-split, have all five scores in 0..1, at least 5 scored questions, hit@5 of at least 0.5, a non-empty retrieval for every scored question and at most 10 retrieved chunks per question; finally the results directory must be unchanged and the lock fingerprint identical. Run locally the same commands took about 10 s to ingest (66 chunks) and 3 s per variant (9 answerable questions: V0 hit@5 1.00, V3 hit@5 1.00). V4/V5 (cross-encoder download) are not in the smoke |
| Backend • dependency audit (eval extra) | `uv run --extra eval --with pip-audit python ../ci/pip_audit_gate.py --require fastapi fastembed ragas`: the same gate and waiver file for the `eval` extra (ragas and its dependencies), which the job above does not install; fails if `ragas` is not in the audited set. The one finding it had, `diskcache` PYSEC-2026-2447 (no fixed version; reached only through ragas), is waived with a reason and expiry |
| Backend • functional (Postgres + pgvector) | Alembic migration round trip (`upgrade head`, `downgrade base`, `upgrade head`), then `pytest -m functional` against `pgvector/pgvector:pg16` and `redis:7-alpine` services; a step installs the `redis-server` binary (service not started) so one test can start its own Redis and kill it |
| Backend • RabbitMQ integration (real broker) | A `rabbitmq:3.13-alpine` service container and `tests/integration/test_rabbitmq_real.py` (marker `rabbitmq`, skipped unless `RABBITMQ_TEST_URL` is set): publish then consume one message; the queue is durable and the message persistent (re-declaring the queue as non-durable is refused by the broker); `connect()` reuses its connection; a malformed message lands in the dead-letter queue; a `TransientError` is retried through the retry queue; after a SIGTERM-style stop, messages not yet started are redelivered |
| Secret scan (gitleaks) | `gitleaks` 8.18.4 (download checked against a pinned SHA-256) over the **full git history** (`fetch-depth: 0`) and over the working tree, with `.gitleaks.toml` (default rules plus one reviewed allowlist entry); also fails if a `.env`-style file (`.env`, `prod.env`, `.env.local`; not `.env.example`) is tracked. Findings today: none after the allowlist (see below) |
| Frontend • lint + test + build | ESLint + `tsc --noEmit` (any error fails the job), Vitest with coverage (report uploaded as the `frontend-coverage` artifact), `npm audit --omit=dev --audit-level=high` (high severity fails), production build |
| Docker • build images + nginx test | Builds the backend and frontend images, checks the backend runs non-root with the models baked in, and runs `ci/nginx_test.sh` against the frontend container: the three security headers plus the CSP (and no HSTS over plain HTTP) on `/`, an unknown SPA path and an `/assets/` file, HSTS only with `X-Forwarded-Proto: https`, exactly one of each security header on `/api/` with the API's `no-store` kept, `/assets` redirects relative, unknown path returns `index.html`, an 11 MB body gets `413` |
| Docker • Trivy image scan | Trivy (pinned `aquasec/trivy` container) on both images; **fails on CRITICAL** vulnerabilities that have a fix (`--ignore-unfixed`). The frontend image runs `apk upgrade` because its base image lagged behind Alpine fixes |
| Docker • compose stack + API smoke | `docker compose -f docker-compose.yml -f docker-compose.ci.yml up --build`, waits for `/ready` and the worker's healthcheck (printing health, state and restart count each poll, and the worker and RabbitMQ logs if it times out), then `ci/api_smoke.sh`: register, log in (cookie), upload pasted text, wait until `ready`, upload a one-page PDF (read by the `pdf_worker` child process inside the backend image; asserts the extraction report, and a broken PDF must be `422`), wait until no document is pending, check `/ready` reports `redis: up`, search (asserts the retrieval hits and the answer, `cache: miss`), search again (must be `X-Cache: hit` with the same answer and sources, and `/api/system/cache` must count it), log out. The smoke script was run against a local backend with real Postgres, Redis and models (only the compose build itself was not run here) |
| Backend • end-to-end (`scripts/e2e.sh`, stub LLM) | No Docker: starts `ci/fake_llm.py`, migrates, starts uvicorn and the ingest worker against Postgres, Redis and RabbitMQ service containers, then registers two users, uploads `samples/*.pdf`, waits for `ready`, kills the worker with `SIGKILL` mid-ingest and checks the next worker recovers the document, searches (stub answer, citations include the HELD paragraph), and checks the second user gets "I could not find that in your documents." and a `404` on the first user's document. Any failed step fails the job |
| Browser • Playwright end-to-end | Playwright (Chromium, `e2e/`) against the same stack: register, upload, status polling until `ready`, search, logout, log in again. Screenshots are uploaded as the `e2e-screenshots` workflow artifact |

**CI hygiene (D5).** Every third-party action in `ci.yml` is pinned to the full commit SHA of its major tag, with the tag in a comment (`actions/checkout`, `astral-sh/setup-uv`, `actions/setup-node`, `actions/upload-artifact`, `actions/cache`, `docker/setup-buildx-action`, `docker/build-push-action`); `tests/unit/test_ci_workflow.py` fails on any `uses:` that is not a 40-character SHA. The workflow token is read-only (`permissions: contents: read`). Service images (`pgvector/pgvector:pg16`, `redis:7-alpine`, `rabbitmq:3.13-alpine`, `aquasec/trivy:0.58.2`) are **not** pinned by digest: the digests could not be looked up, so they remain tag-pinned. `tests/unit/test_d5_hygiene.py` fails if `.claude/settings.json` or any tracked file (except captured test evidence) contains an absolute user path: a Windows profile path in any letter case, `/Users/<name>` or `/home/<name>/` (CC-091), and fails when an audit waiver is within 14 days of expiry.

**Current dependency-audit waivers** (`ci/pip_audit_waivers.json`, 49 entries; the gate fails on an expired one and the unit test above warns 14 days earlier): `pillow` 1 entry, expires **2027-01-22** (owner-approved one-month waiver; the plan is to replace fastembed, which needs the owner's approval and is not done); and, all expiring **2027-03-20**, `filelock` 39, `orjson` 3, `dnspython` 2, `langgraph-sdk` 2, `diskcache` 1, `multidict` 1. Each has a reason in the file.

**Secret scan result (CC-126, measured Dec 2026 with gitleaks 8.18.4, 115 commits):** the default rules reported 2 findings, both `generic-api-key` in `graphify-out/cache/stat-index.json` (commit `e36e342`, a graphify cache that maps source file paths to hashes; the "key" is a file name, not a credential; the file is no longer tracked and the folder is git-ignored). They are allowlisted by path in `.gitleaks.toml` (anchored at the repository root, so a real key in a same-named file elsewhere is still reported; likewise the made-up value `sk-abcdef123456` that ticket A9's log-redaction test uses; the history scan covers the commits reachable from the checked-out commit only, `--log-opts=HEAD`, not other branches); the working tree of a clean checkout has no findings, and a planted AWS key and GitHub token are detected (the scan does find things). `docker-compose.yml` still holds dev-only credentials (`postgres/postgres`, `guest/guest`, a placeholder `JWT_SECRET_KEY`), which are in the allowed set and which production config validation refuses.

No secrets are used. The stack jobs add `docker-compose.ci.yml`, which starts `ci/fake_llm.py` (a stand-in OpenAI-compatible endpoint) and points `GEMINI_BASE_URL` at it, so the answer text in those tests is a fixed fake string; retrieval, embeddings, ingestion and the database are real. Answer quality against a real model is not tested in CI. The CI overlay also turns off the login, register and search rate limits so the tests can repeat actions from one IP.

**End-to-end checks** with the included fictional judgment (*Meera Raghavan v. Coastline Builders*): upload → status reaches `ready` → ask questions whose answers are in specific paragraphs (force majeure, rate of compensation, the car-parking charge) → check the answer matches the judgment and the cited passages are the right ones; ask something not in the document and check it answers "I could not find that in your documents"; log in as a second user and check the first user's document is never returned.

**Live Gemini run (D1 batch, December 2026, `gemini-3.5-flash-lite`; first round 14 provider calls, about 47 with the fix round below):** `pytest -m live` passed 12 of 12 in 52.7 s in the first round (it now has 16 tests, with the four conflicting-document cases; they passed after the T-D1-4 fix, the single-chunk injection set was re-run on the final prompt, 10 of 10): `GET /models` lists the default model; the sample question was answered "No ... an extension of 6 months (25 March 2020 to 25 September 2020) and no more [3]" (passage 3 is the HELD paragraph); a second user got "I could not find that in your documents." with no LLM call; none of 10 documents with injected instructions was obeyed (each answer still gave the 9% rate). A real-browser run through the app with the same model (register, paste, upload the sample PDF, search, second user; re-run after the UI and answer-check changes) passed 9 of 9 checks: [`docs/test-evidence/D1/`](docs/test-evidence/D1/README.md). One run each; provider 429 handling is not covered. The browser run showed "RELEVANCE: 0.0%" on the HELD passage because the page printed the sigmoid of a strongly negative cross-encoder logit as a percentage (T-D1-1); the page now shows the rank ("Match 3 of 5") instead. `scripts/e2e.py` refuses to start when its ports are already listening, stops everything it started on Ctrl-C or SIGTERM, and deletes its test users and Redis keys when it ends.

Recorded result of a real local run (December 2026, Qwen2.5-3B-Instruct, top-k 5), shown in the screenshots and video:

| Check | Result |
|---|---|
| Upload sample PDF → ingestion | ✅ `ready` in a few seconds, 5 chunks |
| *"Did the COVID-19 pandemic excuse the whole delay in handing over possession?"* | ✅ "No … only an extension of 6 months (25 March 2020 to 25 September 2020) is covered by the force majeure clause", citing the HELD paragraph |
| Ranking | The ISSUES and HELD passages, which hold the question and the answer, were both retrieved, ranked 1st and 3rd |
| Same question from a second account | ✅ "I could not find that in your documents", 0 passages retrieved |

### Retrieval quality: RAGAS evaluation, before vs after

Harness and dataset: [`backend/eval/`](backend/eval/README.md).

- **Corpus:** 13 judgments, 376 chunks. 12 are public-domain Georgia Court of Appeals opinions from the Caselaw Access Project, mostly construction and lease disputes chosen to look alike. The 13th is the fictional sample.
- **Questions:** 150, each with a reference answer and evidence quotes copied verbatim from the judgment. 50 exact-term, 50 paraphrased, 37 needing two distant passages, 13 unanswerable.
- **Split:** 50 for tuning (`dev`, 46 answerable), **100 held out** (`test`) for the numbers in the table below. The 91 answerable test questions are scored. The split is a hash of the question id, frozen in `backend/eval/dataset/split_manifest.json` and checked by a unit test. `eval.run` defaults to `dev` and refuses `--split test` or `all` without `--final`; each variant can be run with `--final` only once (a lock file records it).
- **Metrics:** context precision and recall on the top 5 chunks (the same formulas as RAGAS `IDBasedContextPrecision` / `IDBasedContextRecall`, written out in `eval/metrics.py`; on the 46 dev questions at k = 3, 5 and 8 they gave identical values to RAGAS in 138 of 138 comparisons, and a unit test repeats that check whenever RAGAS is installed), plus hit@5, MRR@10 and nDCG@10. None of them uses an LLM, so the numbers are repeatable.

Recorded run, December 2026. Δ is against V0, with a 95% paired-bootstrap interval:

| Variant | Context precision | Context recall | Hit@5 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|
| **V0** original (cosine + `ts_rank_cd`) | 0.154 | 0.588 | 0.670 | 0.474 | 0.507 |
| V1 dense only | 0.152 | 0.582 | 0.659 | 0.473 | 0.507 |
| V2 BM25 only | 0.180 | 0.709 | 0.758 | 0.550 | 0.588 |
| V3 RRF(dense, BM25) | 0.180 | 0.692 | 0.758 | 0.519 | 0.567 |
| **V4 RRF + re-rank (shipped)** | **0.198** (+0.044 [+0.024, +0.066]) | **0.742** (+0.154 [+0.077, +0.236]) | **0.791** (+0.121 [+0.044, +0.198]) | **0.610** (+0.136 [+0.065, +0.207]) | **0.635** (+0.128 [+0.066, +0.193]) |
| V5 dense + re-rank | 0.193 | 0.725 | 0.780 | 0.598 | 0.619 |

**What it shows**
- **Every metric improved, and the intervals exclude zero.** Precision rose 29% and recall 26%.
- **Precision has a ceiling:** most questions have only 1–2 relevant chunks, so the best possible precision@5 is about **0.27**. V4 reaches 75% of that ceiling; V0 reached 58%.
- **The old keyword part added almost nothing.** V0 ≈ V1 (dense only), because ANDing every query term made `ts_rank_cd` match long questions rarely.
- **BM25 alone beats dense alone on this corpus,** since legal questions name parties, statutes and amounts.
- **The re-ranker gives the biggest single gain.**

**Caveats**
- The questions were written by Claude subagents and only partly checked by a person.
- The corpus is small, 376 chunks.
- Answer-level metrics (faithfulness, answer relevancy) need an LLM judge and were **not** run.

#### Dev split: baseline and parameter tuning (CC-113, CC-114)

The test-split table above is the only held-out result. Tuning looked at the 50 dev questions only (46 answerable, so one question moves hit@5 by 0.022). Same pipelines on **dev** (run 2026-12-22; the Δ-against-V0 paired-bootstrap intervals are in `backend/eval/results/summary_dev.md`):

| Variant | Context precision | Context recall | Hit@5 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|
| V0 original (V1 gives the same values on dev) | 0.165 | 0.630 | 0.717 | 0.486 | 0.514 |
| V2 BM25 only | 0.196 | 0.772 | 0.826 | 0.638 | 0.672 |
| V3 RRF(dense, BM25) | 0.196 | 0.750 | 0.826 | 0.577 | 0.621 |
| **V4 RRF + re-rank (shipped; the dev baseline)** | **0.200** [0.165, 0.235] | **0.761** [0.641, 0.870] | **0.826** [0.717, 0.935] | **0.611** [0.502, 0.719] | **0.653** [0.567, 0.739] |
| V5 dense + re-rank | 0.200 | 0.761 | 0.826 | 0.586 | 0.615 |

(The brackets on V4 are its own 95% bootstrap interval, `results/dev_baseline.json`. Latency p50 on this machine: V4 about 820 ms, dominated by the re-ranker.)

**Tuning result: no change.** 32 trials, all in the ledger [`backend/eval/results/tuning_ledger.md`](backend/eval/results/tuning_ledger.md) (full records in `tuning_ledger.json`): `RETRIEVAL_CANDIDATES`, `RRF_K`, `RERANK_CANDIDATES`, `BM25_K1`, `BM25_B`, then combinations, plus a higher final `top_k`, a per-document cap and a minimum re-rank score for the known defect L4. The best trials were `RERANK_CANDIDATES=20` (recall +0.054 [-0.011, +0.130], hit@5 +0.065 [0.000, +0.152], 3 questions better, 1 worse) and `RETRIEVAL_CANDIDATES=100` (recall and hit@5 +0.043 [0.000, +0.109], 2 better, 0 worse). Neither is adopted: the baseline's own interval is about ±0.11, the effect is not monotonic in the setting (`RERANK_CANDIDATES` 15, 20, 30, 50 give +0.011, +0.054, 0, 0), and 100 candidates per branch is a third of this 376-chunk corpus. `RRF_K`, `BM25_K1`, `BM25_B` and candidates of 20 or 30 change nothing at k = 5, because the cross-encoder re-sorts the fused top 30. A per-document cap (recall -0.24 for cap 2) and a minimum re-rank score (-0.12 at 0.05) make results worse. A higher final top_k raises dev recall and hit (top 8: 0.870 and 0.913; top 10: 0.902 and 0.935) but lowers precision (0.141 and 0.117) and sends more text to the LLM; it needs the owner's decision, as do the other ideas listed with their expected effect at the end of the ledger. The defaults in `config.py` are unchanged. The owner's target for the later single test run is recall ≥ 0.85 and hit@5 ≥ 0.90; the dev baseline is 0.761 and 0.826, so parameter tuning alone is not expected to reach it.

## 12. Getting started

### Option A — Docker (whole stack)

Requirements: Docker with Compose v2.

```bash
git clone https://github.com/RidhinSamuel/CaseCompass.git
cd CaseCompass
cp .env.example backend/.env      # then set GEMINI_API_KEY (https://aistudio.google.com/apikey) and JWT_SECRET_KEY (the example has APP_ENV=production, which refuses to start without a strong secret)
docker compose up --build         # no manual migration step: the one-shot `migrate` service runs `alembic upgrade head` first
```

| Service | URL |
|---|---|
| Web app | http://localhost:5173 |
| API + Swagger docs | http://localhost:8000/docs |
| RabbitMQ management | http://localhost:15672 (guest / guest) |

Compose runs Postgres (pgvector), a one-shot `migrate` service (applies the Alembic migrations, then exits; the API and the worker start only after it succeeds), RabbitMQ, the API, one ingest worker and the nginx-served frontend. Redis also starts (query cache and shared rate-limit counters, `maxmemory 128mb` with `allkeys-lru`, no persistence, not published to the host) but nothing depends on it: the API works without it and the worker does not use it, see the [Redis section](#redis-optional-query-cache-and-shared-rate-limits). **This compose file is for local development and CI only.** The published ports (5432, 5672, 15672, 8000), the `postgres`/`guest` credentials and the JWT secret in it are marked `DEV ONLY` and must not be exposed publicly; there is no production compose file or reverse proxy in this repo (see the Neon section below for the supported deployment path). The backend image build retries the embedding and re-ranker model downloads (5 attempts, growing pause) so a transient Hugging Face failure does not fail the build; the image contents are unchanged. Memory limits are set per the guidance below: API 2 GB, worker 1 GB, frontend 128 MB (these are limits chosen from the ~580 MB-per-process figure, not measured under load). RabbitMQ is "healthy" only when its AMQP listener accepts connections, and the API and worker wait for that (`depends_on: service_healthy`); the worker also retries the broker connection itself and restarts on failure (see Ingestion reliability). The worker's healthcheck reads a heartbeat file that the worker's event loop touches every 15 seconds (`app/workers/heartbeat.py`; unhealthy when it is older than 90 s), so a hung loop or consumer is detected; a long embedding job runs in a thread and does not stop the heartbeat, and a broker outage is not detected by it (the connection reconnects by itself and the worker logs it). Container logs are rotated by Docker (`json-file`, 3 files of 10 MB per container). Values in `docker-compose.yml`'s `environment:` override `backend/.env` (so local Docker runs in development mode). Scale workers with `docker compose up --scale worker=3` (remove the worker's `container_name` first).

### Observability

- **Request id.** Every API response carries `X-Request-ID`. A client-supplied value is kept when it is, as a whole (`fullmatch`, so a trailing newline is refused), 1 to 64 characters of `[A-Za-z0-9._-]`, otherwise a UUID4 hex is generated (an unsafe value is never echoed or logged). The id is in every log line written while the request runs (`[id]` in the text format, `request_id` in JSON) and on error responses, including the `500` page.
- **Access log.** One `app.access` line per request: method, path **without the query string**, status and duration in ms. Control characters in the logged path (a percent-decoded `%0a` is a real newline) are escaped (`\n`, `\x1b`), and the text formatter escapes them in every message, so a client cannot forge a second log line; a traceback keeps its lines. Request and response bodies are never logged, so search questions and document text cannot reach the logs (a test searches a unique string and greps the captured logs). The Dockerfile starts uvicorn with `--no-access-log` because its own access log prints the query string and has no request id.
- **Secrets in logs.** A filter masks bearer/basic tokens, `password=`, `token=`, `api_key=` style values (also JSON fields, cookie tokens and `GEMINI_API_KEY=...`) and the password in connection URLs, in the message and in tracebacks. It is pattern based: a secret in a free-text sentence with no such key name is not recognised.
- **`GET /metrics`** (Prometheus text format, `casecompass_http_requests_total{method,route,status}`, `casecompass_http_request_duration_seconds` histogram, `casecompass_queue_published_total`, plus `casecompass_rerank_duration_seconds` (histogram) and `casecompass_rerank_failures_total`, `casecompass_llm_request_duration_seconds` (histogram) and `casecompass_llm_errors_total{kind}` for the API process). The `route` label is the route template (`/api/documents/{document_id}`), and URLs that match no route are all `unmatched`, so ids and scanner paths cannot create series; there are at most 500 series per process, then an `overflow` label. No label holds a user, email, case, document id or query text. The counters are in memory per uvicorn process (`WEB_CONCURRENCY` processes, a scrape hits one of them) and reset on restart. **Exposure:** the shipped nginx only proxies `/api/` and answers `/metrics` with an explicit `404` (checked in `ci/nginx_test.sh`), but the dev compose file publishes the API on port 8000 (DEV ONLY), which serves `/metrics` without authentication; in any real deployment keep the API port on the internal network and scrape it from there, or set `METRICS_ENABLED=false`.
- **Worker metrics (CC-104).** The worker is a separate process, so its counters are not on the API's `/metrics` (that endpoint only sees its own process). With `WORKER_METRICS_PORT` above 0 the worker starts a small stdlib HTTP server (`app/workers/metrics_server.py`, a daemon thread) that answers `GET /metrics` with the worker's own registry and `404` for any other path: `casecompass_ingest_jobs_total{outcome=ingested|skipped|not_found|failed|retry}`, `casecompass_ingest_failures_total`, `casecompass_ingest_job_duration_seconds` (histogram), and the re-rank series (the worker does not re-rank, so those stay 0 there). In compose it listens on `worker:9101` inside the compose network and the port is not published (a test checks the worker service has no `ports:`); read it with `docker compose exec worker python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:9101/metrics').read().decode())"` or scrape it from another container. Each endpoint also renders the other process's metric families, always at 0 (the API's `/metrics` shows `casecompass_ingest_failures_total 0` however many documents the worker failed), so a 0 on the API endpoint does not mean "no failures": read ingest series from the worker endpoint and HTTP, re-rank and LLM series from the API. The worker's metrics handler has a 10 s socket timeout. Same rules as the API: no per-user, document or query label (outcome and error kind come from closed sets, anything else is counted as `other`), in memory, reset on restart, unauthenticated. nginx still answers `/metrics` with `404`, and the worker port is not behind nginx at all.
- **Worker logs.** Every line written while a job runs carries ` job=<document id>` in the text format and `job_id` in JSON (a context variable set in `process_document`; the job id is the document id, there is no separate id). The heartbeat timer thread runs in a copy of the job's context, so its lines carry the id too; the sweeper is outside any job and carries none. A busy or invalid metrics port is logged as a warning and the worker runs without metrics (it never stops ingestion). The request id is `-` (the upload request's id is not put in the queue message), and with `LOG_FORMAT=json` uvicorn's own start-up lines stay plain text. Logs `Ingested document <id>: N chunks (attempt n)` and failures with the document id, and the sweeper logs its counts; it uses the same `LOG_LEVEL` and `LOG_FORMAT`. Its metrics are described above.

### Option B — local development

Requirements: Python 3.11+ (CI runs the backend unit and smoke tests on 3.11 and 3.13; 3.12 is not tested), [`uv`](https://github.com/astral-sh/uv), Node.js 20+, and Postgres 16 with pgvector + RabbitMQ (easiest: `docker compose up postgres rabbitmq`). Redis is optional: leave `REDIS_URL` empty, or run one yourself (for example `docker run -p 6379:6379 redis:7-alpine`) and set `REDIS_URL=redis://localhost:6379/0`.

```bash
# Backend API
cd backend
uv sync --extra dev
export GEMINI_API_KEY=...            # or put it in backend/.env
uv run alembic upgrade head
uv run uvicorn app.main:app --reload # http://localhost:8000

# Ingest worker (second terminal)
cd backend && uv run python -m app.workers.ingest_worker

# Frontend (third terminal)
cd frontend
npm install
npm run dev                          # http://localhost:5173, proxies /api to :8000
```

### Deploying with Neon (database) and a container host

Neon is managed Postgres with the **pgvector** extension, so it holds everything: users, documents and chunk vectors, in one database. Nothing else needs a separate vector database.

1. **Neon:** create a project. Copy both connection strings: the **pooled** one (host contains `-pooler`) for the app, and the **direct** one for migrations. A `postgresql://…` URL is accepted as-is; the app switches it to the psycopg driver.
2. **Create the tables** once, and again after each schema change, using the direct URL:
   ```bash
   cd backend
   DATABASE_URL='postgresql://…direct…/neondb?sslmode=require' uv run alembic upgrade head
   ```
3. **API service:** build `backend/Dockerfile`. Set `APP_ENV=production`, `DATABASE_URL` (pooled), `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `RABBITMQ_URL` and `CORS_ORIGINS` (your frontend URL). Health check: `/ready`.
4. **Worker service:** same image, start command `python -m app.workers.ingest_worker`, same variables.
5. **Frontend:** e.g. Vercel, building `frontend/` with `VITE_API_BASE_URL=https://<your-api-host>/api`.

Memory (`docker-compose.yml` uses the same numbers): each API or worker process uses about **580 MB** with the embedding model loaded. Give the worker 1 GB, and the API 1 GB with `WEB_CONCURRENCY=1` or 2 GB with the default two processes. **The PDF reader processes count too.** Each API process may run `PDF_EXTRACT_MAX_PARALLEL` readers, each capped at `PDF_EXTRACT_MEMORY_MB` of address space (an upper bound of its memory), so the API container needs at least `WEB_CONCURRENCY x (580 + PDF_EXTRACT_MAX_PARALLEL x PDF_EXTRACT_MEMORY_MB)` MB. The container also runs uvicorn's supervisor process (28 MB measured) and the multiprocessing resource tracker (16 MB), so the budget is `WEB_CONCURRENCY x (580 + PDF_EXTRACT_MAX_PARALLEL x PDF_EXTRACT_MEMORY_MB) + 44`. The defaults give 2 x (580 + 2 x 200) + 44 = **2004 MB**, inside the 2048 MB `mem_limit` of `docker-compose.yml` with **44 MB** to spare (the earlier defaults, 220 MB per reader, gave 2084 MB with the supervisor, above the limit; the first defaults, 1024 MB per reader, gave 5256 MB before the supervisor is added). `backend/tests/unit/test_a3_retest_fixes.py::test_default_pdf_budget_fits_the_backend_container_limit` and `test_a3_retest2.py::test_memory_budget_counts_every_process_in_the_backend_container` read the defaults, the Dockerfile's `WEB_CONCURRENCY` default and the compose `mem_limit` and fail if the sum no longer fits; the readers' `oom_score_adj` of 1000 makes the kernel kill a reader first. With the 200 MB cap the 610,929-byte hostile file (inflates to 200 MB) is still read (`201`, 9.5 s) and so is a 300-page PDF with an image on every page (0.6 s); these were not measured in a real 2 GB container (the backend image cannot be built in the test environment). A reader needs about 103 MB of address space before it opens a PDF (measured), so values below about 110 MB make every upload fail with `422`; when you raise the memory, raise the container limit by `WEB_CONCURRENCY x PDF_EXTRACT_MAX_PARALLEL x` the increase.

### Run fully offline with an open-source LLM

The answer step only needs an **OpenAI-compatible** chat endpoint, so no code change is needed to swap Gemini for a local model. The screenshots and video were made this way, on a 4-core CPU with no GPU:

```bash
# 1. Serve a small open model (Qwen2.5-3B-Instruct, ~2 GB, 4-bit GGUF) with llama.cpp
python -m venv llm && . llm/bin/activate
pip install "llama-cpp-python[server]" huggingface_hub
python -c "from huggingface_hub import hf_hub_download as d; d('Qwen/Qwen2.5-3B-Instruct-GGUF','qwen2.5-3b-instruct-q4_k_m.gguf',local_dir='models')"
python -m llama_cpp.server --model models/qwen2.5-3b-instruct-q4_k_m.gguf \
  --model_alias qwen2.5-3b-instruct --n_ctx 4096 --port 8081

# 2. Point the backend and worker at it
export GEMINI_BASE_URL=http://127.0.0.1:8081/v1
export GEMINI_MODEL=qwen2.5-3b-instruct
export GEMINI_API_KEY=local          # any non-empty value
```

The embedding model (MiniLM) already runs locally. On that CPU, ingesting the sample judgment takes a few seconds and an answer takes about 15–30 seconds. Any other OpenAI-compatible server works the same way, e.g. Ollama at `http://localhost:11434/v1` or vLLM.

### TLS and HSTS behind a proxy

The shipped nginx listens on plain HTTP (port 80) only; TLS is terminated by a proxy or load balancer in front of it. That proxy **must set `X-Forwarded-Proto: https`** (and overwrite any value the client sent): nginx sends `Strict-Transport-Security` only when it sees that header, so without it HSTS is never sent. A client that fakes the header over plain HTTP gains nothing: browsers ignore HSTS on insecure transport (RFC 6797 section 8.1). nginx also hides the API's own security headers on `/api/` (`proxy_hide_header`), so the client gets exactly one `Content-Security-Policy`, `Referrer-Policy`, `X-Frame-Options`, `X-Content-Type-Options` and (only behind TLS) `Strict-Transport-Security`; the API's `Cache-Control: no-store` on `/api/auth/*` still passes through. `absolute_redirect off` keeps redirects such as `/assets` to `/assets/` relative, so they never turn into an `http://` URL behind the TLS proxy.

### Running the tests

Run the backend tests through `uv run` (the locked environment): the system Python has no `fakeredis`, and without it the Redis-based unit tests fail.

```bash
cd backend
uv run ruff check app tests eval alembic ../ci
uv run pytest -m smoke
uv run pytest -m unit --cov=app
# functional tests need a live Postgres with migrations applied:
RUN_FUNCTIONAL_TESTS=1 DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/case_compass_test \
  uv run pytest -m functional
# live Gemini tests (real provider calls, 12 per run): skipped unless GEMINI_API_KEY is set AND -m live is given
GEMINI_API_KEY=... RUN_FUNCTIONAL_TESTS=1 LLM_REQUESTS_PER_MINUTE=0 DATABASE_URL=... uv run pytest -m live
# Docker-free end-to-end with a stub LLM (needs Postgres+pgvector, Redis, RabbitMQ; see scripts/e2e.py)
scripts/e2e.sh

cd ../frontend
npm run lint && npm test -- --run && npm run build
```

## 13. Configuration reference

All settings are environment variables (or `backend/.env`), defined in `backend/app/core/config.py`. `backend/tests/unit/test_env_example.py` fails if `config.py`, `.env.example` and this table name different settings (the only extras allowed here are `FORWARDED_ALLOW_IPS`, read by uvicorn, and the frontend build argument `VITE_API_BASE_URL`).

| Variable | Default | Meaning |
|---|---|---|
| `APP_ENV` | `development` | `production` enables the safety checks and hides API docs |
| `APP_NAME` | `Case Compass` | API title in the OpenAPI schema |
| `DEBUG`, `LOG_LEVEL` | `false`, `INFO` | |
| `LOG_FORMAT` | `text` | `text` or `json` (one object per line: `ts`, `level`, `logger`, `message`, `request_id`, `job_id` while a worker job runs, `exc`); secrets are masked in both |
| `METRICS_ENABLED` | `true` | serves `GET /metrics` |
| `WORKER_METRICS_PORT`, `WORKER_METRICS_HOST` | `0` (off), `127.0.0.1` | the ingest worker serves its own `/metrics` on this port (a separate process, so the API cannot show its counters); compose sets `9101` and `0.0.0.0` inside the container and does not publish the port |
| `WORKER_HEARTBEAT_FILE` | `/tmp/worker.heartbeat` | file the worker touches every 15 s; read by the worker container healthcheck |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/case_compass` | |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | `10`, `20` | SQLAlchemy pool |
| `DB_CONNECT_TIMEOUT` | `15` | Seconds; serverless Postgres such as Neon can take a few seconds to wake |
| `RABBITMQ_URL` | `amqp://guest:guest@localhost:5672/` | |
| `RABBITMQ_CONNECT_TIMEOUT_SECONDS`, `RABBITMQ_CONNECT_RETRY_SECONDS` | `120`, `2` | The worker waits this long for the broker at startup, retrying at this interval, then exits non-zero (`0` = one attempt) |
| `RABBITMQ_INGEST_QUEUE` | `case_compass.ingest` | Retries use `<name>.retry`, dead letters `<name>.dlq` |
| `MAX_INGEST_ATTEMPTS` | `3` | Tries per document before it is marked `failed` |
| `INGEST_RETRY_BACKOFF_SECONDS` | `5` | First retry delay after a transient error; doubles each attempt, max 300 |
| `PENDING_REQUEUE_AFTER_SECONDS` | `300` | Sweeper re-publishes documents `pending` longer than this |
| `PROCESSING_TIMEOUT_SECONDS` | `900` | Sweeper treats a `processing` document older than this as abandoned |
| `PROCESSING_MAX_SECONDS` | `0` | Hard deadline per document: the worker stops refreshing `updated_at` after this many seconds, so a hung embedding call is recovered by the sweeper. `0` = 3 x `PROCESSING_TIMEOUT_SECONDS` |
| `INGEST_SWEEP_INTERVAL_SECONDS` | `300` | How often the worker runs the sweeper; `0` = off |
| `REDIS_URL` | empty (no Redis) | Optional Redis for the query cache and shared rate-limit counters; password in the URL (`redis://:pw@host:6379/0`, `rediss://` for TLS). Compose sets it to its own service |
| `REDIS_TIMEOUT_SECONDS` | `0.25` | Connect and command timeout; a dead Redis costs a request at most this |
| `REDIS_COOLDOWN_SECONDS` | `5` | After a connection error, a timeout or a too-slow search Redis is skipped for this long (a bad value or wrong key type does not count) |
| `QUERY_CACHE_ENABLED` | `true` | `false` = never use the cache (rate limits can still use Redis) |
| `QUERY_CACHE_TTL_SECONDS` | `3600` | Lifetime of one cached answer |
| `QUERY_CACHE_SEMANTIC_THRESHOLD` | `1.0` | Cosine similarity from which a differently worded question reuses an answer; **`1.0` = off, exact repeats only (default)**. At 0.95 the tester measured 9 of 40 different-answer pairs reused (T-B1-1); below 1.0 a wording guard must also agree, but the retest still got 25 of 54 new different-answer pairs through it at 0.95 (T-B1-10), see section 5 |
| `QUERY_CACHE_BUDGET_MS` | `150` | Redis time one search may spend in total (search limits, cache, LLM cap); once spent the remaining Redis calls of that search are skipped and the cache alone skips itself for `REDIS_COOLDOWN_SECONDS` |
| `QUERY_CACHE_MAX_ENTRIES_PER_USER` | `50` | Recent (embedding, answer) entries kept per user for semantic matching; `0` = no semantic matching |
| `HF_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | |
| `EMBEDDING_BACKEND` | `local` | `local` (fastembed) or `hf` (Inference API) |
| `EMBEDDING_DEVICE` | `cpu` | `cuda` needs `fastembed-gpu` |
| `EMBEDDING_CACHE_DIR` | fastembed default | Where model files are stored |
| `EMBEDDING_DIM` | `384` | Must match the model and the migration |
| `HF_TOKEN` | — | Only for `EMBEDDING_BACKEND=hf` |
| `GEMINI_API_KEY` | — | **Required** for answers |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | |
| `GEMINI_BASE_URL` | Google's OpenAI-compatible endpoint | Point at any OpenAI-compatible API, including a local model (see [Run fully offline](#run-fully-offline-with-an-open-source-llm)) |
| `RETRIEVAL_CANDIDATES` | `50` | Candidates from each branch (dense, BM25) before fusion |
| `LLM_TIMEOUT_SECONDS` | `30` | Per attempt |
| `LLM_MAX_RETRIES` | `2` | Retries on 429 / 5xx / timeouts, with backoff |
| `LLM_REQUESTS_PER_MINUTE` | `10` | Cap on LLM calls per minute (`0` = off): global when `REDIS_URL` is set, per API process otherwise |
| `SEARCH_RATE_LIMIT_PER_MINUTE` | `6` | Per user (`0` = off) |
| `SEARCH_RATE_LIMIT_PER_DAY` | `200` | Per user (`0` = off) |
| `RRF_K` | `60` | Reciprocal Rank Fusion constant |
| `BM25_K1`, `BM25_B` | `1.2`, `0.75` | BM25 term-frequency saturation and length normalisation |
| `HNSW_EF_SEARCH` | `200` | pgvector HNSW search breadth for the dense branch |
| `RERANK_ENABLED` | `true` | Cross-encoder re-ranking on/off |
| `RERANK_MODEL` | `Xenova/ms-marco-MiniLM-L-6-v2` | Any fastembed `TextCrossEncoder` model; baked into the Docker image |
| `RERANK_CANDIDATES` | `30` | Fused chunks sent to the re-ranker |
| `RERANK_BATCH_SIZE` | `8` | Pairs per ONNX call (lower = less peak memory) |
| `JWT_SECRET_KEY` | placeholder | **Set a random ≥32-char value in production** |
| `JWT_ALGORITHM` | `HS256` | `HS256`, `HS384` or `HS512` only |
| `JWT_ISSUER`, `JWT_AUDIENCE` | `case-compass`, `case-compass-api` | Written into every token and required on decode |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Lifetime of the access JWT / `cc_access` cookie (replaces `JWT_EXPIRE_MINUTES`) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Lifetime of the refresh token / `cc_refresh` cookie |
| `LOGIN_RATE_LIMIT_PER_MINUTE` | `5` | Failed logins per minute per email and per client IP, then `429` (`0` = off) |
| `LOGIN_IP_INFLIGHT_MARGIN` | `3` | Slack for attempts of one IP that are still running (T-R1-2): refused at once when the IP's counted failures plus its other running attempts reach the limit plus this margin |
| `REGISTER_RATE_LIMIT_PER_MINUTE` | `5` | Registrations per minute per client IP (`0` = off) |
| `MAX_RAW_TEXT_CHARS` | `2000000` | Longest `raw_text` / PDF text accepted (`422`) |
| `MAX_METADATA_BYTES`, `MAX_METADATA_DEPTH` | `16384`, `6` | Size (compact JSON) and nesting limit for client `metadata` |
| `MAX_PDF_PAGES`, `PDF_EXTRACT_TIMEOUT_SECONDS` | `500`, `30` | PDF page cap and time box (the PDF reader process is killed at the time box, `422`) |
| `PDF_EXTRACT_MEMORY_MB`, `PDF_EXTRACT_MAX_PARALLEL` | `200`, `2` | Memory cap (MB, `0` = off) of each PDF reader process, and how many run at once per API process (budget formula in section 12) |
| `PDF_EXTRACT_MAX_PER_USER`, `PDF_EXTRACT_QUEUE_WAIT_SECONDS` | `1`, `1` | PDF reader slots one user may hold per API process (`429` beyond), and seconds a request waits for a free slot (`503` with `Retry-After: 5` after) |
| `PDF_EXTRACT_MAX_PER_IP`, `PDF_EXTRACT_RESERVED_SLOTS`, `PDF_EXTRACT_EXPRESS_SECONDS` | `1`, `1`, `8` | Fairness between accounts, per API process: parses one client IP may run or wait for (`429` beyond), slots kept as an express lane, and the express lane's time box and the reader-time allowance per minute, charged to the account and to the client IP and shared through Redis when it is configured (`503` with `Retry-After` when exceeded) |
| `FORWARDED_ALLOW_IPS` (read by uvicorn, set in the Dockerfile and compose) | `127.0.0.1` in the image, `172.29.250.10` (nginx) in compose | Peers whose `X-Forwarded-For` / `X-Forwarded-Proto` the API believes; addresses or networks, comma separated; never `*` |
| `MAX_DOCUMENTS_PER_USER`, `MAX_TOTAL_CHARS_PER_USER` | `0`, `0` | Per-user caps, `409` when reached (`0` = off) |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:3000` | JSON list or comma-separated; also the allowed `Origin`/`Referer` for cookie-authenticated writes (CSRF check) |
| `VITE_API_BASE_URL` (frontend build) | `/api` | Set if the API is on another domain |

**Compose network.** `docker-compose.yml` fixes the network (`172.29.250.0/24`) and the nginx container's address (`172.29.250.10`) so the backend can trust that one address for `X-Forwarded-For`. If Docker refuses to start because the subnet overlaps a network on your host, set `CC_NETWORK_SUBNET` and `CC_PROXY_IP` (an address inside it, for example `10.77.0.0/24` and `10.77.0.10`) in the shell or in a `.env` file next to `docker-compose.yml` (not `backend/.env`); `FORWARDED_ALLOW_IPS` then follows `CC_PROXY_IP`. They are Compose variables, not backend settings.

## 14. Project structure

```
CaseCompass/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app: CORS, security headers, error handler, routers, RabbitMQ lifespan
│   │   ├── api/
│   │   │   ├── deps.py            # get_current_user (Bearer header or cookie → User, CSRF check)
│   │   │   └── routes/            # auth.py, documents.py, search.py, health.py
│   │   ├── core/                  # config.py (settings), security.py (bcrypt, PyJWT), csrf.py, rate_limit.py, logging.py
│   │   ├── db/                    # base.py (declarative base, timestamps), session.py (engine, get_db)
│   │   ├── models/                # user.py, refresh_token.py, document.py, chunk.py
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── core/chunk_meta.py     # allowed `permissions` / `source` values (CC-034)
│   │   ├── services/              # auth_tokens (refresh tokens), pdf_extract, pdf_isolation + pdf_worker (killable PDF reader process), chunker, embeddings, hybrid_search, fusion, reranker, rag
│   │   ├── queue/rabbitmq.py      # aio-pika publish/consume client (retry queue, DLQ, graceful stop)
│   │   └── workers/               # ingest_worker.py, requeue.py (stuck-document sweeper), ingest_meta.py
│   ├── alembic/                   # migrations 0001_initial, 0002 HNSW, 0003 BM25 columns, 0004 unique chunk index, 0005 refresh tokens
│   ├── eval/                      # retrieval evaluation: dataset (13 judgments, 150 questions, frozen dev/test split), harness (ingest, run, report, tune, guard), results and the tuning ledger
│   ├── tests/{smoke,unit,functional,security,live}/   # live = real Gemini, only with -m live
│   ├── pyproject.toml, uv.lock
│   └── Dockerfile                 # multi-stage, embedding + re-ranker models baked in, non-root
├── frontend/
│   ├── src/
│   │   ├── api/apiSlice.ts        # RTK Query endpoints
│   │   ├── app/                   # Redux store + typed hooks
│   │   ├── features/{authSlice,themeSlice}.ts
│   │   ├── components/            # Navbar (sidebar / top bar), StatusBadge, ThemeToggle
│   │   └── pages/                 # Login, Register, Dashboard, Documents, CaseDetail, Search, Settings
│   ├── eslint.config.js           # ESLint flat config (typescript-eslint, react-hooks)
│   ├── tests/                     # Vitest + Testing Library
│   ├── nginx.conf, security-headers.conf, Dockerfile
│   └── vite.config.ts
├── docs/
│   ├── CaseCompass_Walkthrough.mp4        # narrated video walkthrough
│   ├── CaseCompass_Project_Overview.pdf   # project walkthrough with screenshots
│   ├── metrics/                           # agent token/time dashboard (dashboard.html), metrics.json, tests_latest.json
│   └── screenshots/
├── samples/                       # fictional judgment for testing
├── graphify-out/                  # generated code knowledge graph (navigation aid)
├── .github/workflows/ci.yml
├── ci/                            # CI helpers: api_smoke.sh (incl. the cache-hit check), nginx_test.sh (incl. /metrics is 404), fake_llm.py, pip_audit_gate.py (`--require` for the eval extra) + pip_audit_waivers.json, eval_smoke_check.py (checks the `eval-smoke` job's result files)
├── scripts/
│   ├── e2e.sh, e2e.py             # Docker-free end-to-end against a stub LLM (CI job e2e-mock)
│   └── build_metrics.py           # builds docs/metrics/metrics.json and dashboard.html from a session transcript and the GitHub Actions API
├── e2e/                           # Playwright browser tests (run in CI against the compose stack)
├── docker-compose.yml             # local dev stack (DEV ONLY ports and credentials)
├── docker-compose.ci.yml          # CI overlay: fake LLM, rate limits off
└── .env.example
```

### Development observability dashboard

`docs/metrics/dashboard.html` (open it in a browser, no server needed) shows how the AI agents that built this project spent tokens and time: per work item (developer vs tester vs rework), every agent run (sortable), CI pass/fail by branch, the latest automated test counts, and the main session's token use. Regenerate it with `python3 scripts/build_metrics.py --transcript <session>.jsonl` (needs `gh` for the CI runs). Limits: the harness reports one combined token number per agent (no input/output split, no price); agents resumed after a rate limit show only their last report; the test counts in `docs/metrics/tests_latest.json` are copied by hand from the last independent retest, not measured by the script.

## 15. Known limitations and what I'd improve

**Chunk metadata**
- **Tags and source (CC-034):** tags can be set only when a document is created (there is no edit endpoint), the search tag and source filters exist in the API but the Search page has no control for them yet, and `permissions` has the single value `private`: no sharing between users exists. Migration `0007` rewrites the chunks of PDF documents once to set `source`, which is slow on a very large table.

**Evaluation**
- Have a person review all 150 evaluation questions (today only spot-checked), and grow the corpus beyond 376 chunks. One dev question (cap_08-q10) cites the same evidence passage as a test question.
- Add answer-level metrics (faithfulness, answer relevancy) with an LLM judge from a different model family than the generator, and run the full retrieval evaluation in CI (only a 3-document dev-split smoke runs there today).

**Retrieval quality** (each would be measured with the harness before adopting)
- Chunk judgments and statutes by their structure (numbered paragraphs, sections) and store paragraph/page numbers for precise citations.
- Try a legal-domain or larger embedding model, and a larger or legal-tuned re-ranker.
- Keep BM25 term statistics in their own tables once a user has tens of thousands of chunks (today they are computed per query).

**Performance and robustness**
- Observability gaps (CC-104): `/metrics` counters are per process (the API and the worker each expose their own) and unauthenticated, no tracing, and `/ready` reports the broker from local connection state only.
- Redis: add `requirepass`/TLS to a production Redis (the dev compose has none), keep per-user cache memory bounded across cases (per-user entries are bounded only by TTL and Redis's LRU, not by count), and make semantic reuse worth switching on: it is off by default (T-B1-1) and, with the wording guard, reuses few real rewordings while still letting through wrong pairs that differ in a stop word or a symbol (T-B1-10), so a real gain needs a check that understands meaning (for example a cross-encoder or a small LLM comparing the two questions) and its own measurement against the tester's pairs.
- Search and auth rate limits and (since D4) the PDF reader's express-lane usage are shared through Redis when it is configured; still open for the PDF reader (T-A3-14): about 6 to 8 distinct client addresses keep the express lane busy (measured above), which needs a per-IP upload rate limit or a global express-lane budget, and the per-IP parse cap (`PDF_EXTRACT_MAX_PER_IP`) is still counted per process.
- Move blocking DB calls out of `async` routes. (Idempotent ingestion, re-queueing of stuck documents and retry/dead-lettering are built, see [Ingestion reliability](#ingestion-reliability); still open: verify them against a real broker in CI, and consume or alert on the dead-letter queue.)

**Features**
- OCR for scanned pages (today they are detected and reported, not read); store page numbers on chunks so citations can say "page 34"; DOCX support; streaming answers; shared public-law corpus alongside private documents; team workspaces.

## 16. License

MIT (as declared in `backend/pyproject.toml`). PyMuPDF is AGPL-3.0: fine for open-source and personal use; closed-source commercial use needs an Artifex licence or a switch to `pypdf`.
