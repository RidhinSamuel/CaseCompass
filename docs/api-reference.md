# API reference

Section 8 of the former single-file README.

## 8. API reference

Base path `/api`. All routes except register, login, refresh, logout and health/ready need an access token, sent either as the `cc_access` httpOnly cookie (set by login; what the web app uses) or as `Authorization: Bearer <JWT>` (curl, scripts, tests); the header wins if both are present. Cookie-authenticated writes also need an allowed `Origin`/`Referer` (see [security](security.md)). Interactive docs at `http://localhost:8000/docs` (disabled when `APP_ENV=production`).

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/auth/register` | Create account `{email, password (≥8), full_name?}` → `201` user; `409` if the email is registered (`"Email already registered. Try signing in instead."`); `429` + `Retry-After` after `REGISTER_RATE_LIMIT_PER_MINUTE` requests per IP |
| `POST` | `/api/auth/login` | Form fields `username`, `password` → `{access_token, token_type}` and sets the `cc_access` (15 min) and `cc_refresh` (7 days, path `/api/auth`) httpOnly cookies. Wrong password and unknown email both give the same `401`; `429` + `Retry-After` once `LOGIN_RATE_LIMIT_PER_MINUTE` failures per minute were seen for the email or the client IP |
| `POST` | `/api/auth/refresh` | Uses the `cc_refresh` cookie: rotates it (the old one is revoked) and issues a new access token and cookies; `401` and cleared cookies if it is missing, unknown, revoked or expired |
| `POST` | `/api/auth/logout` | Revokes the refresh token and clears both cookies → `204` (also without a session) |
| `GET` | `/api/auth/me` | Current user |
| `POST` | `/api/documents` | Create from text `{title, raw_text, case_id?, metadata?, tags?}` (`raw_text` of only whitespace or invisible characters (zero-width space, BOM, soft hyphen, control characters such as `\x01` or `\x7f`, U+FFFC; the same rule as a blank `case_id`, which becomes "no case") is `422`; a stored blank document that reaches the worker is marked `failed` with "document has no text to index" (also for invisible-only text)) (`tags`: see Chunk metadata in [pipeline 6.4](ai-ml-pipeline.md#64-hybrid-retrieval--backendappserviceshybrid_searchpy); the stored `source` is `paste`) → `201`, queued; `422` if `raw_text` is longer than `MAX_RAW_TEXT_CHARS` (2,000,000), if `metadata` holds NaN, Infinity or an out-of-range number, or if `metadata` is over `MAX_METADATA_BYTES` (16 KB of compact JSON) or `MAX_METADATA_DEPTH` (6) levels deep (the 422 body lists field, type and message only, never the submitted value); the server-owned `metadata` keys `ingest`, `extraction` and `page_count` are dropped; `409` when `MAX_DOCUMENTS_PER_USER` or `MAX_TOTAL_CHARS_PER_USER` is reached (both `0` = off by default, pending owner numbers) |
| `POST` | `/api/documents/upload` | Multipart `title`, `case_id?` (blank means no case: empty, whitespace of any kind, or only invisible format characters such as a zero-width space; the case list uses the same rule in SQL), `tags?` (repeat the field for each tag), `file` (PDF ≤10 MB) → `201`, queued (stored `source` is `upload`); the response's `extraction` field lists pages that were not read (scanned / blank). Errors: `413` too big, `415` not a PDF, `422` no page with extractable text / encrypted / malformed page tree / too many pages / read timeout / text too long / NUL character in `title`, `case_id` or a tag, more than 10 tags or one over 40 characters, `409` quota reached |
| `GET` | `/api/documents` | Your documents, newest first; each has `failure_reason` (a short fixed sentence, only when `status` is `failed`) |
| `GET` | `/api/documents/{id}` | One of your documents (`404` if it isn't yours) |
| `DELETE` | `/api/documents/{id}` | Delete document and its chunks → `204` |
| `POST` | `/api/documents/{id}/retry` | Re-queue a `failed` document (`409` otherwise, also for the second of two concurrent retries: the row is locked, and for a row whose stored metadata cannot be decoded the update only matches `status = 'failed'`; such a row keeps its still-valid extraction report and page count, everything else in its metadata is reset) |
| `GET` | `/api/cases` | Your cases, newest activity first. A case is not stored anywhere: it is your documents grouped by `case_id` (documents without one are in no case). Each item: `{case_id, document_count, chunk_count, status_counts{status: n}, last_activity}`. Only counts are read, so a document with unreadable metadata still counts |
| `GET` | `/api/cases/{case_id}` | One case with its `documents` (newest first). `404 "Case not found"` when you have no document with that id, also when another user does (existence is not revealed). The id is a path (`:path`), so an encoded `/`, `?`, `#`, `%` or space works |
| `GET` | `/api/system/cache` | The caller's own query cache counters `{enabled, redis, scope, hits, semantic_hits, misses, bypassed, stored, not_stored, bad_values, hit_ratio, semantic_threshold, ttl_seconds, this_process}`; other users' counters are never shown, login needed |
| `GET` | `/api/system/info` | Configured model names for the Settings page: `{embedding_model, embedding_dim, llm_model, rerank_model}`; no secrets, login needed |
| `POST` | `/api/search` | `{query, case_id?, top_k (1–20, default 5), tags? (any-of), source? (upload|paste)}` → `{query, answer, hits[], cache}` (each hit also has `source` and `tags`); `cache` (and the `X-Cache` header) is `hit`, `semantic-hit`, `miss` or `bypass` (see the [Redis section](architecture.md#redis-optional-query-cache-and-shared-rate-limits)) |
| `GET` | `/health` | Liveness (process up) |
| `GET` | `/ready` | Readiness (database reachable) → `200` `{status, redis, rabbitmq}` / `503`; `redis` is `up`, `down` or `disabled`; `rabbitmq` is `up` while this API process believes the broker is usable, else `down`: `down` before the first connect, from when aio-pika reports the connection lost until it reports it restored, after a failed publish and after close (state kept with the connection's close and reconnect callbacks, no network call); neither changes the status code |
| `GET` | `/metrics` | Prometheus text metrics of this process (see "Observability" in [deployment](deployment.md#observability)); not in the OpenAPI schema; `404` with `METRICS_ENABLED=false`; not proxied by nginx |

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

