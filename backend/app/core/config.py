"""Application configuration loaded from environment variables.

All secrets and environment-specific values live here. Never hard-code
credentials in source. Use `.env` for local dev; the file is git-ignored.
"""
import json
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Placeholder secrets that must never be used in production.
_INSECURE_SECRETS = {
    "change-me-in-prod",
    "docker-dev-secret-key-change-me",
    "test-secret",
    "ci-secret",
}


# Measured resident size of one API process with the embedding model loaded (docs/deployment.md section 12).
API_PROCESS_FOOTPRINT_MB = 580
# Measured on uvicorn with `--workers 2`: the supervisor process (28 MB) plus the multiprocessing
# resource tracker (16 MB) that run besides the API workers (T-A3-13).
UVICORN_SUPERVISOR_MB = 44


class Settings(BaseSettings):
    """Central settings object. Values are read from env vars and `.env`."""

    # --- App ---
    app_name: str = Field(default="Case Compass", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    debug: bool = Field(default=False, alias="DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    # `text` (one compact line) or `json` (one object per line) on stdout (CC-104).
    log_format: str = Field(default="text", alias="LOG_FORMAT")
    # File the ingest worker touches every 15 s; the container healthcheck reads its age.
    worker_heartbeat_file: str = Field(
        default="/tmp/worker.heartbeat", alias="WORKER_HEARTBEAT_FILE"
    )
    # GET /metrics (Prometheus text). Not proxied by the shipped nginx; see docs/deployment.md section 12.
    metrics_enabled: bool = Field(default=True, alias="METRICS_ENABLED")
    # The ingest worker is a separate process, so the API's /metrics cannot see its counters. When
    # this is > 0 the worker serves its own `/metrics` on this port (0 = off, the default).
    worker_metrics_port: int = Field(default=0, ge=0, le=65535, alias="WORKER_METRICS_PORT")
    # Bind address of that listener. Use 0.0.0.0 inside a container; never publish the port.
    worker_metrics_host: str = Field(default="127.0.0.1", alias="WORKER_METRICS_HOST")

    # --- Database (Postgres + pgvector) ---
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/case_compass",
        alias="DATABASE_URL",
    )
    db_pool_size: int = Field(default=10, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=20, alias="DB_MAX_OVERFLOW")
    # Serverless Postgres (e.g. Neon) can take a few seconds to wake from idle.
    db_connect_timeout: int = Field(default=15, gt=0, alias="DB_CONNECT_TIMEOUT")

    # --- Redis (optional: query cache + shared rate-limit counters; see docs/architecture.md "Redis") ---
    # Empty = Redis is not used at all. A password goes in the URL: redis://:password@host:6379/0
    # (rediss:// for TLS). Redis is always optional: if it is unreachable the app keeps working
    # (no cache, in-process rate limits).
    redis_url: str = Field(default="", alias="REDIS_URL")
    # Connect and command timeout, so a dead Redis costs a request at most this long.
    redis_timeout_seconds: float = Field(default=0.25, gt=0, le=5, alias="REDIS_TIMEOUT_SECONDS")
    # After a Redis error every Redis call is skipped for this long (circuit breaker), so an
    # outage does not add the timeout to every request.
    redis_cooldown_seconds: float = Field(default=5.0, ge=0, alias="REDIS_COOLDOWN_SECONDS")

    # --- Query cache (POST /api/search; needs REDIS_URL) ---
    query_cache_enabled: bool = Field(default=True, alias="QUERY_CACHE_ENABLED")
    # Lifetime of one cached answer; Redis also evicts the least recently used keys when full.
    query_cache_ttl_seconds: int = Field(default=3600, ge=1, alias="QUERY_CACHE_TTL_SECONDS")
    # Semantic matching: a different question whose embedding has at least this cosine similarity
    # to a cached one (same user, case, documents version and settings) reuses its answer.
    # DEFAULT 1.0 = OFF, exact repeats only (T-B1-1): measured with the app's embedder, at 0.95 a
    # wrong answer was reused for 9 of 40 question pairs that need different answers (negation,
    # swapped parties, other numbers) and even 0.99 reused 2 of 40; in a legal-answer app a wrong
    # reused answer is worse than a slow one. Below 1.0 a lexical guard (same numbers, negations,
    # names and content-word sequence) is also applied, but it is NOT reliable: the retester
    # still got wrong reuse on 25 of 54 adversarial pairs (T-B1-10). See docs/architecture.md "Redis".
    query_cache_semantic_threshold: float = Field(
        default=1.0, ge=0, le=1, alias="QUERY_CACHE_SEMANTIC_THRESHOLD"
    )
    # Time one search may spend on the cache (all its Redis calls added up, milliseconds). Once
    # spent, the rest of the cache work is skipped for that request and the circuit breaker opens
    # for REDIS_COOLDOWN_SECONDS, so a slow Redis cannot make a search slower than no cache (T-B1-6).
    query_cache_budget_ms: int = Field(default=150, ge=1, alias="QUERY_CACHE_BUDGET_MS")
    # Recent (embedding, answer) pairs kept per user for semantic matching. 0 = no semantic matching.
    query_cache_max_entries_per_user: int = Field(
        default=50, ge=0, le=1000, alias="QUERY_CACHE_MAX_ENTRIES_PER_USER"
    )

    # --- RabbitMQ ---
    rabbitmq_url: str = Field(
        default="amqp://guest:guest@localhost:5672/", alias="RABBITMQ_URL"
    )
    # The worker waits this long (seconds) for the broker to accept connections at startup,
    # retrying every RABBITMQ_CONNECT_RETRY_SECONDS; 0 = a single attempt.
    rabbitmq_connect_timeout_seconds: int = Field(
        default=120, ge=0, alias="RABBITMQ_CONNECT_TIMEOUT_SECONDS"
    )
    rabbitmq_connect_retry_seconds: float = Field(
        default=2.0, gt=0, alias="RABBITMQ_CONNECT_RETRY_SECONDS"
    )
    rabbitmq_ingest_queue: str = Field(
        default="case_compass.ingest", alias="RABBITMQ_INGEST_QUEUE"
    )
    # Ingestion reliability (see app/workers/ingest_worker.py and requeue.py).
    # A document is tried at most this many times, then marked failed with a reason.
    max_ingest_attempts: int = Field(default=3, ge=1, le=20, alias="MAX_INGEST_ATTEMPTS")
    # Delay before the first retry of a transient error; doubles per attempt, capped at 5 min.
    ingest_retry_backoff_seconds: float = Field(
        default=5.0, ge=0, alias="INGEST_RETRY_BACKOFF_SECONDS"
    )
    # Sweeper: re-publish documents still `pending` after this long (queue was down).
    pending_requeue_after_seconds: int = Field(
        default=300, ge=1, alias="PENDING_REQUEUE_AFTER_SECONDS"
    )
    # Sweeper: a `processing` document older than this is assumed to belong to a dead worker.
    processing_timeout_seconds: int = Field(
        default=900, ge=1, alias="PROCESSING_TIMEOUT_SECONDS"
    )
    # Hard processing deadline: the worker stops refreshing `updated_at` once one document has
    # been processing this long, so a hung embedding call becomes "stuck" and the sweeper
    # recovers it. 0 = 3 x PROCESSING_TIMEOUT_SECONDS.
    processing_max_seconds: int = Field(default=0, ge=0, alias="PROCESSING_MAX_SECONDS")
    # The worker runs the sweeper this often (seconds); 0 turns the built-in sweeper off.
    ingest_sweep_interval_seconds: int = Field(
        default=300, ge=0, alias="INGEST_SWEEP_INTERVAL_SECONDS"
    )

    # --- Hugging Face / RAG ---
    hf_embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2", alias="HF_EMBEDDING_MODEL"
    )
    # "local" runs the model on this machine with ONNX Runtime (no credits);
    # "hf" calls the Hugging Face Inference API (needs HF_TOKEN and credits).
    embedding_backend: Literal["local", "hf"] = Field(
        default="local", alias="EMBEDDING_BACKEND"
    )
    # "cuda" requires the `onnxruntime-gpu` package instead of `onnxruntime`.
    embedding_device: Literal["cpu", "cuda"] = Field(default="cpu", alias="EMBEDDING_DEVICE")
    # Where downloaded model files are stored (None = the Hugging Face cache, HF_HOME).
    embedding_cache_dir: str | None = Field(default=None, alias="EMBEDDING_CACHE_DIR")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_base_url: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta/openai/",
        alias="GEMINI_BASE_URL",
    )
    # Resilience for the answer-generation call. The OpenAI SDK retries
    # 408/409/429/5xx and connection errors with exponential backoff and
    # honours the server's Retry-After header.
    llm_timeout_seconds: float = Field(default=30.0, gt=0, alias="LLM_TIMEOUT_SECONDS")
    llm_max_retries: int = Field(default=2, ge=0, alias="LLM_MAX_RETRIES")
    # Cap on outgoing LLM calls per minute (0 = no cap). With REDIS_URL set the count is shared
    # by all API processes, so this is the global cap: keep it at or below your Gemini quota.
    # Without Redis it applies per API process: divide the quota by the number of processes.
    llm_requests_per_minute: int = Field(default=10, ge=0, alias="LLM_REQUESTS_PER_MINUTE")
    hf_token: str | None = Field(default=None, alias="HF_TOKEN")
    embedding_dim: int = Field(default=384, alias="EMBEDDING_DIM")

    # --- Retrieval tuning ---
    # Each branch (dense vector search, BM25 keyword search) returns this many
    # candidates; their union is fused with Reciprocal Rank Fusion.
    retrieval_candidates: int = Field(default=50, ge=1, le=500, alias="RETRIEVAL_CANDIDATES")
    rrf_k: int = Field(
        default=60, ge=1, alias="RRF_K",
        description="RRF constant: fused score = sum over branches of 1 / (RRF_K + rank)",
    )
    bm25_k1: float = Field(default=1.2, ge=0, alias="BM25_K1")
    bm25_b: float = Field(default=0.75, ge=0, le=1, alias="BM25_B")
    # pgvector HNSW search breadth. The user_id filter is applied after the
    # index scan, so this must comfortably exceed RETRIEVAL_CANDIDATES.
    hnsw_ef_search: int = Field(default=200, ge=1, le=1000, alias="HNSW_EF_SEARCH")
    # Cross-encoder re-ranking of the top RERANK_CANDIDATES fused chunks.
    rerank_enabled: bool = Field(default=True, alias="RERANK_ENABLED")
    rerank_model: str = Field(default="Xenova/ms-marco-MiniLM-L-6-v2", alias="RERANK_MODEL")
    rerank_candidates: int = Field(default=30, ge=1, le=200, alias="RERANK_CANDIDATES")
    # Pairs scored per ONNX call. Small batches keep peak memory low (measured:
    # batch 8 adds ~170 MB RSS, batch 64 ~390 MB) at about the same speed.
    rerank_batch_size: int = Field(default=8, ge=1, le=128, alias="RERANK_BATCH_SIZE")

    # --- Per-user search limits (0 = no limit) ---
    search_rate_limit_per_minute: int = Field(
        default=6, ge=0, alias="SEARCH_RATE_LIMIT_PER_MINUTE"
    )
    search_rate_limit_per_day: int = Field(default=200, ge=0, alias="SEARCH_RATE_LIMIT_PER_DAY")

    # --- Auth ---
    jwt_secret_key: str = Field(default="change-me-in-prod", alias="JWT_SECRET_KEY")
    # HMAC algorithms only: the key is a shared secret, so asymmetric or "none"
    # algorithms are refused at startup rather than trusted at decode time.
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = Field(
        default="HS256", alias="JWT_ALGORITHM"
    )
    jwt_issuer: str = Field(default="case-compass", min_length=1, alias="JWT_ISSUER")
    jwt_audience: str = Field(default="case-compass-api", min_length=1, alias="JWT_AUDIENCE")
    # Short-lived access JWT (sent as an httpOnly cookie or a Bearer header).
    access_token_expire_minutes: int = Field(
        default=15, ge=1, le=24 * 60, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    # Long-lived opaque refresh token (httpOnly cookie, only its hash is stored).
    refresh_token_expire_days: int = Field(
        default=7, ge=1, le=90, alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )
    # Failed logins allowed per minute for one email and (separately) one client IP;
    # the next attempt gets 429 + Retry-After. 0 = off.
    login_rate_limit_per_minute: int = Field(
        default=5, ge=0, alias="LOGIN_RATE_LIMIT_PER_MINUTE"
    )
    # Failed-login slack per client IP while attempts are running (T-R1-2): an attempt is refused
    # at once when the failures counted so far plus the other attempts of that IP running right
    # now already reach LOGIN_RATE_LIMIT_PER_MINUTE plus this margin. Failures are only known
    # after the password check, so without it a parallel spray at many accounts is not cut off.
    # A margin that is too small refuses simultaneous correct sign-ins from one address (an office).
    login_ip_inflight_margin: int = Field(default=3, ge=0, alias="LOGIN_IP_INFLIGHT_MARGIN")
    # Registrations allowed per minute per client IP. 0 = off.
    register_rate_limit_per_minute: int = Field(
        default=5, ge=0, alias="REGISTER_RATE_LIMIT_PER_MINUTE"
    )

    # --- Upload and storage limits (CC-014) ---
    # Longest `raw_text` accepted by POST /api/documents and the longest text read from a PDF.
    max_raw_text_chars: int = Field(default=2_000_000, ge=1, alias="MAX_RAW_TEXT_CHARS")
    # Size (bytes of compact JSON) and nesting depth allowed for client `metadata`.
    max_metadata_bytes: int = Field(default=16_384, ge=2, alias="MAX_METADATA_BYTES")
    max_metadata_depth: int = Field(default=6, ge=1, alias="MAX_METADATA_DEPTH")
    # A PDF with more pages is refused with 422; reading one PDF may take this long at most.
    max_pdf_pages: int = Field(default=500, ge=1, alias="MAX_PDF_PAGES")
    pdf_extract_timeout_seconds: float = Field(
        default=30.0, gt=0, alias="PDF_EXTRACT_TIMEOUT_SECONDS"
    )
    # Each PDF is read in a child process (see app/services/pdf_isolation.py) that is killed at
    # the time box. Its address space is capped at PDF_EXTRACT_MEMORY_MB (0 = no cap) and at most
    # PDF_EXTRACT_MAX_PARALLEL such processes run at once per API process (T-A3-10). Budget:
    # WEB_CONCURRENCY x (API_PROCESS_FOOTPRINT_MB + MAX_PARALLEL x MEMORY_MB) + UVICORN_SUPERVISOR_MB
    # must stay inside the container's memory limit; the defaults
    # (2 x (580 + 2 x 200) + 44 = 2004 MB) fit the 2 GB `mem_limit` of the backend in
    # docker-compose.yml with 44 MB to spare (docs/deployment.md section 12, checked by a test; T-A3-13).
    pdf_extract_memory_mb: int = Field(default=200, ge=0, alias="PDF_EXTRACT_MEMORY_MB")
    pdf_extract_max_parallel: int = Field(default=2, ge=1, alias="PDF_EXTRACT_MAX_PARALLEL")
    # Fair sharing of those slots per API process (T-A3-7): one user may hold (run or wait for)
    # at most MAX_PER_USER of them (more: 429), and a request waits at most QUEUE_WAIT seconds
    # for a free slot (then 503 with Retry-After). 0 = do not wait at all.
    pdf_extract_max_per_user: int = Field(default=1, ge=1, alias="PDF_EXTRACT_MAX_PER_USER")
    pdf_extract_queue_wait_seconds: float = Field(
        default=15.0, ge=0, alias="PDF_EXTRACT_QUEUE_WAIT_SECONDS"
    )
    # Fairness between accounts (T-A3-11), per API process. One client IP may run or wait for at
    # most MAX_PER_IP parses (more: 429), however many accounts it uses. The last RESERVED_SLOTS
    # of the slots are an express lane: a parse there is stopped after EXPRESS_SECONDS (503,
    # retry). 0 reserved = no express lane. The reader time is charged to the account and to the
    # client IP (T-A3-14); with Redis configured the usage is shared between API processes.
    pdf_extract_max_per_ip: int = Field(default=1, ge=1, alias="PDF_EXTRACT_MAX_PER_IP")
    pdf_extract_reserved_slots: int = Field(default=1, ge=0, alias="PDF_EXTRACT_RESERVED_SLOTS")
    pdf_extract_express_seconds: float = Field(
        default=8.0, gt=0, alias="PDF_EXTRACT_EXPRESS_SECONDS"
    )
    # Global fair share of the express lane (T-A3-14, D8): a free slot goes to the waiter that
    # used the least reader time in the last minute (account or IP, shared through Redis), and a
    # parse in the express lane that has run QUANTUM seconds is stopped (503, retry) when a
    # waiter with less usage is queued. So a client that uses little waits about QUANTUM seconds
    # for the lane however many addresses flood it. Larger = fewer preemptions of a legitimate
    # slow PDF, longer wait for the others.
    pdf_extract_quantum_seconds: float = Field(
        default=1.0, gt=0, alias="PDF_EXTRACT_QUANTUM_SECONDS"
    )
    # At most this many uploads wait for a reader slot per API process (0 = no cap; T-D8-2). When
    # the queue is full the waiter that used the most reader time gets 503, so a flood cannot
    # keep out a client that used little. Each waiter holds its request body (up to 10 MB).
    pdf_extract_max_waiting: int = Field(default=32, ge=0, alias="PDF_EXTRACT_MAX_WAITING")
    # Per-user caps, checked before each new document (409 when full). 0 = no cap.
    max_documents_per_user: int = Field(default=0, ge=0, alias="MAX_DOCUMENTS_PER_USER")
    max_total_chars_per_user: int = Field(default=0, ge=0, alias="MAX_TOTAL_CHARS_PER_USER")

    # --- CORS ---
    # Accepts a JSON list or a comma-separated string, e.g.
    # CORS_ORIGINS=https://app.example.com,https://www.example.com
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default=["http://localhost:5173", "http://localhost:3000"],
        alias="CORS_ORIGINS",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("["):
                return json.loads(value)
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("database_url", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: Any) -> Any:
        """Accept plain `postgres://` / `postgresql://` URLs, as hosts like Neon
        hand them out, and select the psycopg (v3) driver SQLAlchemy needs."""
        if isinstance(value, str):
            for prefix in ("postgres://", "postgresql://"):
                if value.startswith(prefix):
                    return "postgresql+psycopg://" + value[len(prefix):]
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        """Fail fast on insecure configuration when running in production."""
        if not self.is_production:
            return self
        problems: list[str] = []
        if self.jwt_secret_key in _INSECURE_SECRETS or len(self.jwt_secret_key) < 32:
            problems.append("JWT_SECRET_KEY must be a random string of at least 32 characters")
        if self.debug:
            problems.append("DEBUG must be false")
        if "*" in self.cors_origins:
            problems.append("CORS_ORIGINS must list explicit origins, not '*'")
        if problems:
            raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings singleton."""
    return Settings()


settings = get_settings()
