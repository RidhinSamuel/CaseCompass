# Configuration reference

Section 13 of the former single-file README.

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
| `QUERY_CACHE_SEMANTIC_THRESHOLD` | `1.0` | Cosine similarity from which a differently worded question reuses an answer; **`1.0` = off, exact repeats only (default)**. At 0.95 the tester measured 9 of 40 different-answer pairs reused (T-B1-1); below 1.0 a wording guard must also agree, but the retest still got 25 of 54 new different-answer pairs through it at 0.95 (T-B1-10), see [architecture section 5](architecture.md) |
| `QUERY_CACHE_BUDGET_MS` | `150` | Redis time one search may spend in total (search limits, cache, LLM cap); once spent the remaining Redis calls of that search are skipped and the cache alone skips itself for `REDIS_COOLDOWN_SECONDS` |
| `QUERY_CACHE_MAX_ENTRIES_PER_USER` | `50` | Recent (embedding, answer) entries kept per user for semantic matching; `0` = no semantic matching |
| `HF_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | |
| `EMBEDDING_BACKEND` | `local` | `local` (ONNX Runtime) or `hf` (Inference API) |
| `EMBEDDING_DEVICE` | `cpu` | `cuda` needs `onnxruntime-gpu` instead of `onnxruntime` |
| `EMBEDDING_CACHE_DIR` | Hugging Face cache (`HF_HOME`) | Where model files are stored |
| `EMBEDDING_DIM` | `384` | Must match the model and the migration |
| `HF_TOKEN` | — | Only for `EMBEDDING_BACKEND=hf` |
| `GEMINI_API_KEY` | — | **Required** for answers |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | |
| `GEMINI_BASE_URL` | Google's OpenAI-compatible endpoint | Point at any OpenAI-compatible API, including a local model (see [Run fully offline](deployment.md#run-fully-offline-with-an-open-source-llm)) |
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
| `RERANK_MODEL` | `Xenova/ms-marco-MiniLM-L-6-v2` | A Hugging Face repo with `onnx/model.onnx` and tokenizer files (default is the MiniLM cross-encoder); baked into the Docker image |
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
| `PDF_EXTRACT_MEMORY_MB`, `PDF_EXTRACT_MAX_PARALLEL` | `200`, `2` | Memory cap (MB, `0` = off) of each PDF reader process, and how many run at once per API process (budget formula in [deployment](deployment.md#deploying-with-neon-database-and-a-container-host)) |
| `PDF_EXTRACT_MAX_PER_USER`, `PDF_EXTRACT_QUEUE_WAIT_SECONDS`, `PDF_EXTRACT_QUANTUM_SECONDS`, `PDF_EXTRACT_MAX_WAITING` | `1`, `15`, `1`, `32` | PDF reader slots one user may hold per API process (`429` beyond), seconds a request is queued for a free slot (`503` with `Retry-After: 5` after; was 1 before D8), and the seconds an express-lane parse runs before it is stopped for a waiter that used less reader time (global fair share, T-A3-14), and how many uploads may wait in the queue per API process (a full queue pushes out the heaviest waiter with `503`, T-D8-2) |
| `PDF_EXTRACT_MAX_PER_IP`, `PDF_EXTRACT_RESERVED_SLOTS`, `PDF_EXTRACT_EXPRESS_SECONDS` | `1`, `1`, `8` | Fairness between clients, per API process: parses one client IP may run or wait for (`429` beyond), slots kept as an express lane, and the express lane's time box (`503` with `Retry-After` when a parse is cut off). The reader time of the last minute is charged to the account and to the client IP, shared through Redis when it is configured, and decides who gets a free slot (least used first) |
| `FORWARDED_ALLOW_IPS` (read by uvicorn, set in the Dockerfile and compose) | `127.0.0.1` in the image, `172.29.250.10` (nginx) in compose | Peers whose `X-Forwarded-For` / `X-Forwarded-Proto` the API believes; addresses or networks, comma separated; never `*` |
| `MAX_DOCUMENTS_PER_USER`, `MAX_TOTAL_CHARS_PER_USER` | `0`, `0` | Per-user caps, `409` when reached (`0` = off) |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:3000` | JSON list or comma-separated; also the allowed `Origin`/`Referer` for cookie-authenticated writes (CSRF check) |
| `VITE_API_BASE_URL` (frontend build) | `/api` | Set if the API is on another domain |

**Compose network.** `docker-compose.yml` fixes the network (`172.29.250.0/24`) and the nginx container's address (`172.29.250.10`) so the backend can trust that one address for `X-Forwarded-For`. If Docker refuses to start because the subnet overlaps a network on your host, set `CC_NETWORK_SUBNET` and `CC_PROXY_IP` (an address inside it, for example `10.77.0.0/24` and `10.77.0.10`) in the shell or in a `.env` file next to `docker-compose.yml` (not `backend/.env`); `FORWARDED_ALLOW_IPS` then follows `CC_PROXY_IP`. They are Compose variables, not backend settings.

