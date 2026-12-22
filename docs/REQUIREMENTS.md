# Case Compass requirements and tickets

Ticket-driven, test-driven development plan. The README is the spec. This file turns the README (plus three chosen items from `planCaseCompass.prompt.md`) into tickets, and records the real status of each.

- Written: 2026-12-20, from a read of the code at commit `cf98c74` plus real command runs (listed under "Verification runs").
- Status is based on the code and on tests that were run, not on README claims. Where the README overstates, the ticket says so.
- Orchestrator rule: a ticket is closed only when its acceptance criteria pass in a run the Tester has repeated, and README, `.env.example`, docstrings and (if affected) the overview PDF match the code in the same commit (see `CLAUDE.md`).

## Binding decisions from the owner

1. The README is the spec. Only three unbuilt plan items are in scope: (a) Redis query cache, sessions and shared rate-limit counters; (b) frontend Dashboard, Case detail and Settings/theme-toggle pages; (c) chunk-level `permissions`, `tags` and `source` metadata used to scope retrieval. LangChain agents, a `/documents` docs folder and the medical-research spec are out of scope.
2. Tuning target on the **held-out test split**: context recall >= 0.85 and hit@5 >= 0.90 (today 0.742 and 0.791, from `backend/eval/results/summary_test.md`). Tuning uses the 50-question **dev** split only. The test split is measured once, at the end. Never tune on test.
3. **No precision target.** Precision@5 cannot exceed about 0.27 on this dataset (mean 1.33 relevant chunks per question, so at most 1.33 / 5), and today's 0.198 is already about 75% of that ceiling.
4. Architecture changes need the owner's approval first. They are listed only under "Proposals needing user approval", never as ready tickets.
5. The Gemini key is not available yet. Tickets that need the live API are `Blocked` and have a mock-based variant where one is possible.

## Status key

| Status | Meaning |
|---|---|
| Done-Tested | Implemented, and an automated test I ran covers the behaviour |
| Done-Untested | Implemented (code read), but no automated test covers it, or only incidentally |
| Partial | Part of the ticket is built; the gap is stated |
| Not built | Nothing implemented |
| Blocked | Cannot finish without something outside the repo (key, owner decision, human review) |
| Won't do | Closed on purpose: the owner decided against it, or it is superseded; the reason is in the ticket |

## Summary

| Status | Count |
|---|---|
| Done-Tested | 27 |
| Done-Untested | 7 |
| Partial | 16 |
| Not built | 17 |
| Blocked | 3 |
| Won't do | 2 |
| **Total tickets** | **72** |


| Area | Tickets | Done-Tested | Done-Untested | Partial | Not built | Blocked | Won't do |
|---|---|---|---|---|---|---|---|
| Auth | 5 | 2 | 1 | 0 | 2 | 0 | 0 |
| Documents | 7 | 3 | 1 | 1 | 2 | 0 | 0 |
| Ingestion, chunking, embedding | 7 | 2 | 2 | 1 | 2 | 0 | 0 |
| Retrieval | 5 | 4 | 0 | 0 | 1 | 0 | 0 |
| Answer generation | 5 | 2 | 0 | 0 | 1 | 2 | 0 |
| API and platform | 5 | 3 | 0 | 2 | 0 | 0 | 0 |
| Redis (plan item a) | 4 | 3 | 0 | 0 | 0 | 0 | 1 |
| Frontend | 8 | 0 | 2 | 4 | 2 | 0 | 0 |
| Data model, config | 3 | 2 | 0 | 1 | 0 | 0 | 0 |
| Cleanup and docs | 4 | 0 | 2 | 1 | 0 | 0 | 1 |
| CI, Docker, deploy, observability | 5 | 0 | 1 | 4 | 0 | 0 | 0 |
| Evaluation and tuning | 6 | 0 | 1 | 0 | 4 | 1 | 0 |
| Security test suites and audits | 8 | 0 | 0 | 2 | 6 | 0 | 0 |

Two honest caveats: `Done-Tested` for a ticket means a test I ran covers the main behaviour, not that every edge case is covered (gaps are named in each ticket); and of the three plan items the owner chose, Redis is now built (CC-060, CC-061, CC-063 `Done-Tested`, CC-062 `Won't do`; the independent tester found two High defects in the query cache, T-B1-1 and T-B1-2; the retest verified both fixes and T-B1-3, -4, -5, -7, -8, -9, reopened T-B1-6 (a Redis slower than about 30 ms still slows every search) and opened T-B1-10 (the optional semantic matching's wording guard is easy to defeat; matching is off by default) and T-B1-11 (the cache's time budget switches shared rate limits to per-process counting)) while Case detail/theme and chunk metadata are `Not built` or `Partial`.

In plain words: the core pipeline (auth, upload, PDF reading, chunking, hybrid retrieval, answer generation with a mock LLM, per-user isolation at retrieval level) is implemented and tested. What is not: the ingest worker has no tests at all, reliability work (idempotent worker, stuck-document re-queue, blocking DB calls) is unbuilt, security hardening beyond basics is unbuilt, none of the three plan items is complete (the Dashboard and Settings pages exist but are partial), the tuning target is unmet and untouched, and live Gemini behaviour has never been checked in this session.


### Verification runs (2026-12-20, this worktree)

| Command | Result |
|---|---|
| `cd backend && uv run pytest -m unit -q` | 58 passed, 20 deselected |
| `uv run pytest -m smoke -q` | 4 passed |
| `uv run ruff check app tests` | all checks passed |
| `RUN_FUNCTIONAL_TESTS=1 DATABASE_URL=...case_compass_test uv run pytest -m functional` (after `alembic upgrade head`) | First run: 4 passed, **1 failed** (`test_register_login_me`, `409`: user `alice@example.com` left in the test DB by an earlier run). After deleting that user: 5 passed. Immediate re-run: 1 failed again. The test is not repeatable |
| `uv run pytest -m unit --cov=app` | total 78%; `workers/ingest_worker.py` 0%, `queue/rabbitmq.py` 45%, `api/routes/documents.py` 73% |
| `cd frontend && npm ci && npm test -- --run` | 3 files, 5 tests passed |
| `npm run lint` | passes, but `lint` is only `tsc --noEmit` (no ESLint) |
| `npm audit --omit=dev` | 2 vulnerabilities (1 high, 1 moderate): `react-router` / `react-router-dom` 6.x (open-redirect, ReDoS advisories) |
| `uv run --with pip-audit pip-audit` (Python 3.13 env from `uv.lock`) | advisories in `pillow` (42), `filelock` (39), `pyasn1` (4), `orjson` (3), `langgraph-sdk` (2), `ecdsa` (2), `dnspython` (2), `cryptography` (2), `python-jose` (1, PYSEC-2026-4298), `multidict` (1) |

Not run: anything needing RabbitMQ, a live Gemini key, Docker, or the eval harness (its DB and `eval` extra were not rebuilt). Eval numbers below are quoted from the committed `backend/eval/results/summary_test.md`.

## Ordered build plan

Rules for parallel worktrees:

- One worktree and branch per batch item. Merge order is the order below.
- **Shared files** (`README.md`, `.env.example`, `docs/CaseCompass_Project_Overview.pdf`, `graphify-out/`) are touched by almost every ticket. To avoid conflicts: each branch edits only its own README section(s) and `.env.example` lines; the PDF and `graphify update .` are regenerated once per batch by the orchestrator after merging, never in a feature branch (binary conflict).
- Alembic revisions are numbered by merge order: `0004` went to CC-021, `0005` and `0006` were taken by refresh tokens and `users.docs_version`, so CC-034 is `0007`. Do not create two heads.
- TDD inside every ticket: write the failing tests first (red), implement (green), then refactor.

### Batch 0 - hygiene (serial, small, do first)

| Item | Tickets | Files touched |
|---|---|---|
| 0a | CC-016 (test idempotency) | `backend/tests/functional/test_auth_flow.py` |
| 0b | CC-090, CC-091 | `requirements.txt`, `.claude/settings.json` |
| 0c | CC-082 | `.env.example`, README section 13 |

### Batch A - independent, run in parallel

| Item | Tickets | Files touched (exclusive to the item) |
|---|---|---|
| A1 Worker reliability | CC-020, CC-021, CC-022, CC-023, CC-024 | `backend/app/workers/ingest_worker.py`, `backend/app/queue/rabbitmq.py`, new `backend/app/workers/requeue.py`, `backend/app/models/chunk.py` (unique constraint only), `backend/alembic/versions/0004_*.py`, new `backend/tests/unit/test_ingest_worker.py`, `backend/tests/unit/test_rabbitmq.py` |
| A2 Auth hardening | CC-003, CC-004, CC-005, CC-124 | `backend/app/api/routes/auth.py`, `backend/app/api/deps.py`, `backend/app/core/security.py`, `backend/pyproject.toml` + `uv.lock` (jose swap), new `backend/tests/unit/test_auth_routes.py`, `backend/tests/security/test_jwt.py` |
| A3 Documents API | CC-010, CC-014, CC-015, CC-053, CC-054 | `backend/app/api/routes/documents.py`, `backend/app/schemas/document.py`, `backend/app/services/pdf_extract.py`, `backend/app/main.py` (error handler and security headers only), new `backend/tests/unit/test_documents_create.py` |
| A4 Prompt hardening | CC-042, CC-122 | `backend/app/services/rag.py`, `backend/tests/unit/test_rag_prompt.py`, `backend/tests/security/test_prompt_injection.py` |
| A5 Security test suites for existing behaviour | CC-120, CC-121, CC-123, CC-125, CC-126 | new files only under `backend/tests/security/`, plus a `security` marker in `backend/pyproject.toml` (one line; coordinate with A2 which also edits `pyproject.toml` - rebase) |
| A6 Eval hygiene + dev baseline + tuning | CC-110, CC-111, CC-113, CC-114 | `backend/eval/**` (new tests, `tune.py`, `guard.py`, `results/dev_*.json`, `results/tuning_ledger.md`). Config defaults are **not** changed here; the tuned values are applied in Batch D |
| A7 Frontend foundations | CC-070, CC-071, CC-072, CC-076, CC-077 | `frontend/src/pages/{Login,Register,Documents,Search}.tsx`, `frontend/src/index.css`, `frontend/package.json` (ESLint), new `frontend/tests/**` |
| A8 CI and Docker | CC-100, CC-101, CC-102, CC-103, CC-104, CC-127 | `.github/workflows/ci.yml`, `backend/Dockerfile`, `docker-compose.yml`, `frontend/nginx.conf`, `backend/app/api/routes/health.py`, `backend/app/core/logging.py`. Does **not** touch the Redis service lines (CC-060 owns them) |

Conflict notes: A2 and A3 both may touch `backend/app/main.py` - A3 owns it, A2 must not edit it. A2 and A5 both edit `pyproject.toml` - trivial rebase.

### Batch B - after Batch A merged

| Item | Tickets | Files touched |
|---|---|---|
| B1 Redis | CC-060, CC-061, CC-062, CC-063, CC-092 | `backend/app/core/config.py`, new `backend/app/services/cache.py`, `backend/app/core/rate_limit.py`, `backend/app/api/routes/search.py`, `backend/app/api/routes/auth.py`, `backend/app/api/deps.py`, `docker-compose.yml`, `.github/workflows/ci.yml`, `backend/app/api/routes/health.py`. Depends on A2 (auth files) and A8 (compose, CI, health) |
| B2 Cases API + frontend pages | CC-073, CC-074, CC-075 | new `backend/app/api/routes/cases.py`, `backend/app/schemas/case.py`, one line in `backend/app/main.py`, `frontend/src/pages/{Dashboard,CaseDetail,Settings}.tsx`, `frontend/src/api/apiSlice.ts`, `frontend/src/App.tsx`, `frontend/src/components/Navbar.tsx`, `frontend/src/features/themeSlice.ts`, `frontend/src/index.css`. Depends on A7 and A3 |

B1 and B2 touch disjoint files and can run in parallel.

### Batch C - after A1, A3 merged

| Item | Tickets | Files touched |
|---|---|---|
| C1 Chunk permissions, tags, source | CC-034 | `backend/app/models/chunk.py`, `backend/alembic/versions/0007_chunk_metadata.py`, `backend/app/workers/ingest_worker.py`, `backend/app/services/hybrid_search.py` (scope clause and SELECT only), `backend/app/schemas/document.py`, `backend/app/api/routes/documents.py`, `backend/app/api/routes/search.py`, `backend/eval/ingest.py` (so the eval DB still builds). Needs owner answers to Q4 and Q5 |

C1 is serial after A1 (shares `ingest_worker.py`, `chunk.py`) and after A3 (shares `documents.py`, `schemas/document.py`). If B1 is still open, C1 rebases on `search.py`.

### Batch D - integration, serial, last

| Item | Tickets | Files touched |
|---|---|---|
| D1 Apply tuned defaults, run the test split once | CC-114 (apply), CC-115 | `backend/app/core/config.py` (defaults only), `.env.example`, README sections 11 and 13, `backend/eval/results/summary_test.md` |
| D2 Docs, PDF, graph | CC-093 | `README.md`, `docs/CaseCompass_Project_Overview.pdf` (regenerate from `docs/pdf-source`), `docs/SESSION_HANDOFF.md`, `graphify-out/` |

### Batch E - blocked on the Gemini key

CC-043 (live Gemini verification), CC-044 (live end-to-end run). Everything else has a mock-based variant that runs earlier.

---

## Tickets

### CC-001 Register a user

- **Type:** FR. **Role:** Developer (done), Tester (add duplicate/validation cases).
- **Source:** README sections 7, 8 (`POST /api/auth/register`).
- **Status:** Done-Tested
- **Evidence:** `backend/app/api/routes/auth.py::register`, `backend/app/schemas/user.py::UserCreate` (password 8-128 chars, `EmailStr`). Functional `tests/functional/test_auth_flow.py::test_register_login_me`: passed on a clean DB (user deleted first), then failed with `409` on the immediate re-run (see CC-016). No test for the duplicate-email `409` or short password `422`.
- **Acceptance criteria:**
  1. Valid payload returns `201` with `id`, `email`, `is_active`, and no password or hash field.
  2. Duplicate email returns `409`.
  3. Password shorter than 8 or longer than 128 returns `422`; malformed email returns `422`.
  4. The stored `hashed_password` is a bcrypt hash and never equals the password.
- **Test plan:** unit (TestClient + stubbed DB session) tests for criteria 2-3 written first; functional test already covers 1 and 4.
- **Dependencies:** CC-016.

### CC-002 Login and JWT issue/verify

- **Type:** FR. **Role:** Developer.
- **Source:** README sections 8, 10.
- **Status:** Done-Tested
- **Evidence:** `backend/app/api/routes/auth.py::login`, `backend/app/core/security.py`; `tests/unit/test_security.py` (3 tests: hash/verify, token round trip, expiry/invalid), functional login step.
- **Acceptance criteria:**
  1. Correct credentials return `{access_token, token_type: "bearer"}`.
  2. Wrong password and unknown email both return `401` with the same body.
  3. Token `sub` is the user UUID and `exp` is `ACCESS_TOKEN_EXPIRE_MINUTES` ahead.
- **Test plan:** unit; criterion 2 needs a route-level unit test (not present today).
- **Dependencies:** CC-004 for abuse protection.

### CC-003 Current-user dependency and protected routes

- **Type:** FR / Security. **Role:** Developer, Security tester.
- **Source:** README section 10.
- **Status:** Done-Tested
- **Evidence:** `backend/app/api/deps.py::get_current_user` reads a Bearer header or the `cc_access` cookie, validates the token on every request, loads the user and rejects bad tokens, non-UUID `sub`, missing and inactive users with `401` and `WWW-Authenticate: Bearer`. `tests/unit/test_auth_routes.py::test_every_non_public_route_rejects_missing_credentials` enumerates every operation from the OpenAPI schema (so a new unprotected route fails it) with an explicit public allow-list; `tests/security/test_jwt.py` covers expired, tampered, `alg: none`, other-secret, non-UUID `sub`, deleted and inactive user; `tests/functional/test_auth_flow.py::test_deleted_user_token_is_rejected` on a real database. Run 2026-12-20: unit 196, security 32, functional 25 passed (twice).
- **Acceptance criteria:**
  1. Every route except register, login, `/health`, `/ready` returns `401` with `WWW-Authenticate: Bearer` when the header is missing.
  2. Expired token, tampered signature, `alg: none` token, token signed with another secret, and token whose `sub` is not a UUID each return `401`.
  3. A valid token for a deleted or `is_active = false` user returns `401`.
- **Test plan:** write the parametrised unit test first (red or green, it documents behaviour); one test per route enumerated from `app.routes` so a new unprotected route fails the test.
- **Dependencies:** none.

### CC-004 Auth endpoint abuse protection

- **Type:** Security. **Role:** Developer, Security tester.
- **Source:** README section 10; plan `Further considerations`; own finding.
- **Status:** Done-Tested
- **Evidence:** `backend/app/api/routes/auth.py`: failed logins counted per lower-cased email and per client IP (`LOGIN_RATE_LIMIT_PER_MINUTE`, default 5, `0` = off), then `429` + `Retry-After` (also for the right password while blocked; successes do not count); unknown email runs one bcrypt verify against a dummy hash (unit test asserts the call); register limited per IP (`REGISTER_RATE_LIMIT_PER_MINUTE`); duplicate email stays `409` with the message `Email already registered. Try signing in instead.` (Q10). `SlidingWindowLimiter` gained `check` and `clear`. Tests in `tests/unit/test_auth_routes.py` and `tests/unit/test_rate_limit.py`. The limiters count in Redis when it is available (CC-063) and per process otherwise. The CC-125 brute-force security test is not part of this ticket.
- **Acceptance criteria:**
  1. More than N failed logins per minute for one email or one client IP returns `429` with `Retry-After` (N configurable, default 5; `0` = off).
  2. Login for an unknown email takes about as long as a wrong password (verify against a dummy hash); a unit test asserts the dummy verify is called.
  3. Register rate-limited per IP.
  4. Decision recorded for enumeration via `409` (see Q10).
  5. Limits use the shared Redis counters when Redis is available (CC-063, built) and the in-process limiter otherwise.
- **Test plan:** unit tests first (fake clock like `tests/unit/test_rate_limit.py`); security test CC-125 loops 50 bad logins.
- **Dependencies:** CC-063 (shared counters) for multi-replica correctness.

### CC-005 JWT and auth-library hardening

- **Type:** Security. **Role:** Developer, Security tester.
- **Source:** README section 10; dependency audit.
- **Status:** Done-Tested
- **Evidence:** `python-jose` replaced by PyJWT (algorithm pinned, HS family only, `iat`/`jti`/`iss`/`aud`/`exp`/`sub` required, wrong `iss`/`aud` rejected, 8 KB cap); `passlib` and the `bcrypt==3.2.0` pin replaced by the `bcrypt` package, with a stored legacy hash verified in a unit test. `pip-audit` on 2026-12-20 no longer lists `python-jose`, `ecdsa`, `pyasn1` or `rsa` (remaining advisories are other packages: pillow, filelock, orjson, dnspython, langgraph-sdk, multidict). Token storage decided as httpOnly cookie plus refresh token (README section 10, Q10): `refresh_tokens` table (migration `0005_refresh_tokens`, upgrade/downgrade/upgrade run), `POST /api/auth/refresh` and `/logout`, CSRF origin check (`app/core/csrf.py`), frontend without `localStorage` token. Verified by unit, functional and Vitest tests; not verified in a real browser (cookie attributes, `SameSite` and `Secure` behaviour are asserted on the `Set-Cookie` headers only).
- **Acceptance criteria:**
  1. JWT library replaced by a maintained one (for example PyJWT) with `algorithms` pinned to the configured algorithm; `pip-audit` shows no advisory for it.
  2. Tokens carry `iat`, `jti`, `iss`, `aud`; decode rejects wrong `iss`/`aud`.
  3. Password hashing moves to a maintained library or the `bcrypt` pin is justified in a comment; existing hashes still verify (unit test with a stored legacy hash).
  4. Decision on token storage (`localStorage` vs `httpOnly` cookie) recorded in README section 10 (see Q10).
  5. All CC-124 JWT attack tests pass.
- **Test plan:** CC-124 written first against the current code (must pass now); add the new-claims tests (red), then swap the library.
- **Dependencies:** CC-124.

### CC-010 Create a document from pasted text

- **Type:** FR. **Role:** Developer, Tester.
- **Source:** README section 8 (`POST /api/documents`).
- **Status:** Done-Tested
- **Evidence:** `documents.py::create_document`, `_save_and_queue`, `_persist`. `tests/unit/test_documents_create.py` (valid payload: row `pending`, caller's `user_id`, one message with the id; broker outage still `201` and row kept; empty title or text `422`, nothing stored) and `tests/functional/test_documents_api_db.py::test_create_document_row_and_message` (real Postgres). Criterion 4 is covered by CC-014 below. All four criteria met.
- **Acceptance criteria:**
  1. Valid payload returns `201`, row has `status = "pending"`, `user_id` of the caller, and one message is published with the document id.
  2. Broker outage still returns `201` and leaves the row `pending` (current behaviour, `_queue` swallows the error).
  3. Empty title or empty text returns `422`.
  4. Size limits: see CC-014.
- **Test plan:** unit tests first, with the `rabbitmq.publish` fake used in `test_upload_route.py`.
- **Dependencies:** CC-014, CC-022 (pending re-queue).

### CC-011 PDF upload validation

- **Type:** FR / Security. **Role:** Developer (done), Security tester (extend, CC-123).
- **Source:** README sections 6.1, 8, 10.
- **Status:** Done-Tested
- **Evidence:** `documents.py::upload_document`; `tests/unit/test_upload_route.py` (6 tests: valid PDF, partly scanned, non-PDF content, wrong extension, blank PDF, too large) - all pass. Checks: `.pdf` extension, `%PDF-` magic bytes, 10 MB cap read in bounded form, parse in `asyncio.to_thread`.
- **Acceptance criteria:**
  1. Wrong extension `415`; wrong magic bytes `415`; over 10 MB `413`; no readable text or encrypted `422`; valid `201`.
  2. Filename stored truncated to 512 chars.
- **Test plan:** exists. Abuse cases move to CC-123.
- **Dependencies:** none.

### CC-012 PDF per-page extraction report

- **Type:** FR. **Role:** Developer (done).
- **Source:** README section 6.1.
- **Status:** Done-Tested
- **Evidence:** `backend/app/services/pdf_extract.py`; `tests/unit/test_pdf_extract.py` (8 tests: text, scanned, blank, mixed, random bytes, encrypted, NUL stripping); `frontend/tests/extraction.test.ts`.
- **Acceptance criteria:** report lists scanned, blank and unread-image pages with 1-based numbers; upload response and list endpoint include it; UI warns on skipped pages.
- **Test plan:** exists.
- **Dependencies:** none.

### CC-013 List, get, delete, retry documents with owner isolation

- **Type:** FR / Security. **Role:** Developer (done).
- **Source:** README sections 8, 10.
- **Status:** Done-Tested
- **Evidence:** `documents.py` (`_get_owned` returns `404` for other users' documents); `tests/unit/test_document_actions.py` (delete own, other user's `404`, missing `404`, retry failed re-queues, retry non-failed `409` x3, retry other user's `404`). No test for `GET /{id}` or `GET /` listing scoped to the caller.
- **Acceptance criteria:**
  1. `GET /api/documents` returns only the caller's rows, newest first.
  2. `GET /{id}` of another user's document is `404`.
  3. Delete removes chunks (cascade) - covered functionally by CC-120.
- **Test plan:** add two unit tests for criterion 1 and 2 first.
- **Dependencies:** none.

### CC-014 Upload and storage abuse limits

- **Type:** Security. **Role:** Developer, Security tester.
- **Source:** README section 10 ("10 MB cap"); own finding.
- **Status:** Retested (retest A3: T-A3-1..6 verified, hostile PDFs repeated against uvicorn; retest A3 round 2: T-A3-7 to T-A3-10 and T-B2-6 verified on a real 2-worker uvicorn; defects T-A3-11 (two accounts lock others out of PDF upload), T-A3-12 (client IP forgeable behind the shipped nginx) and T-A3-13 (memory budget leaves out uvicorn's supervisor) verified by retest A3d; new open defect T-A3-14 (fresh accounts from a few IPs, or about 8 IPs, still lock others out of PDF upload))
- **Evidence:** `config.py` (`MAX_RAW_TEXT_CHARS`, `MAX_METADATA_BYTES`, `MAX_METADATA_DEPTH`, `MAX_PDF_PAGES`, `PDF_EXTRACT_TIMEOUT_SECONDS`, `MAX_DOCUMENTS_PER_USER`, `MAX_TOTAL_CHARS_PER_USER`), `schemas/document.py` (`DocumentCreate` validators, `RESERVED_METADATA_KEYS`, `SearchRequest.case_id`), `pdf_extract.py` (page cap checked before any page is read, text cap), `pdf_isolation.py` + `pdf_worker.py` (PDF read in a child process killed at the time box, memory and CPU limits, bounded slot wait, per-user cap, hang-up handling, minimal environment, output cap), `text_safety.py` (NUL and plain limit messages), `documents.py` (`_check_quota` under a row lock). Tests in `test_documents_create.py` and `test_documents_api_db.py::test_quota_counts_real_rows`. All five criteria met. Caveats: the quota defaults are `0` (off) because the owner has not given numbers (Q11); the quota check now locks the user's row, so two parallel uploads cannot both pass the last slot (T-A3-4); `MAX_PDF_PAGES` is applied to the declared page count (PyMuPDF), not measured against a hostile PDF (CC-123).
- **Acceptance criteria:**
  1. `raw_text` max length enforced (default 2,000,000 chars; configurable) with `413`/`422`.
  2. `metadata` limited in size and depth; keys that collide with server-set fields are ignored.
  3. PDF page cap (default 500) returns `422` with a clear message; extraction time-boxed.
  4. Per-user cap on documents and total stored characters (configurable; `0` = off) returns `429` or `409`.
  5. `case_id` max length 128 on every route that accepts it.
- **Test plan:** unit tests first for each limit; CC-123 adds malformed-PDF cases.
- **Dependencies:** Q11 (quota numbers).

### CC-015 Database calls off the event loop

- **Type:** NFR (reliability). **Role:** Developer, Tester.
- **Source:** README section 15 ("move blocking DB calls out of async routes").
- **Status:** Done-Tested
- **Evidence:** `documents.py`: `_persist`, `_requeue_failed`, `_reset_undecodable` run via `asyncio.to_thread`; PDF parsing already did. Tests `test_create_does_not_block_event_loop`, `test_upload_does_not_block_event_loop`, `test_retry_does_not_block_event_loop` hold the DB commit for 1 s and assert `/health` answers in under 200 ms; CC-010, CC-011, CC-013 tests unchanged and green.
- **Acceptance criteria:**
  1. No synchronous DB call runs on the event loop: either the routes become `def` and publish via `anyio.from_thread`/`asyncio.run_coroutine_threadsafe`, or DB work runs in `asyncio.to_thread`.
  2. A test that blocks the DB call for 1 s while a `/health` request is served shows `/health` answering in < 200 ms.
  3. Behaviour of CC-010, CC-011, CC-013 unchanged (their tests stay green).
- **Test plan:** write the concurrency test first (red), then refactor.
- **Dependencies:** none; do together with CC-014 (same file).

### CC-016 Make the functional suite repeatable

- **Type:** NFR (test hygiene). **Role:** Developer.
- **Source:** `docs/SESSION_HANDOFF.md` open item 5; reproduced in this run.
- **Status:** Done-Tested
- **Evidence:** `test_register_login_me` fails with `409` when its user already exists (run on 2026-12-20: 4 passed, 1 failed).
- **Result:** `test_register_login_me` now uses a per-run uuid email and deletes the user in a `finally`. `pytest -m functional` run 3 times in a row on one DB: 5 passed each time; the users table is empty afterwards.
- **Acceptance criteria:**
  1. The test uses a unique email per run (uuid) and deletes it afterwards.
  2. Running `pytest -m functional` three times in a row against the same DB passes each time.
- **Test plan:** the repeated run is the test.
- **Dependencies:** none.

### CC-020 Ingest worker happy path

- **Type:** FR. **Role:** Developer, Tester.
- **Source:** README sections 5, 6.
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** `backend/app/workers/ingest_worker.py::process_document` claims the document (`processing`, attempt counted), chunks, embeds in batches of 32 (refreshing `updated_at` after each), writes chunks with the document's `user_id`/`case_id` under a row lock, sets `ready` (empty text becomes `ready` with 0 chunks), and marks `failed` with a stored reason on permanent errors. Covered by `tests/unit/test_ingest_worker.py` and `tests/functional/test_ingest_worker_db.py`; ingest worker line coverage 81% (unit).
- **Acceptance criteria:**
  1. Given a pending document, after processing: status `ready`, `chunk_count == len(chunks)`, each chunk has the document's `user_id`, `case_id`, a 384-length embedding and a populated `content_tsv`.
  2. Embedding failure leaves status `failed` and zero chunks.
  3. Unknown document id is skipped without raising.
  4. Missing or non-UUID `document_id` in the message is rejected without crashing the consumer.
- **Test plan:** functional test against Postgres with `embed_texts` monkeypatched to a fake (fast, no model); unit tests for criteria 3-4. Written first.
- **Dependencies:** none.

### CC-021 Idempotent ingestion (no duplicate chunks)

- **Type:** NFR (reliability). **Role:** Developer, Tester.
- **Source:** README section 15; `docs/SESSION_HANDOFF.md`.
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** Fixed: the chunk write deletes the document's old chunks and inserts the new set in one transaction under a row lock; migration `0004` adds a unique `(document_id, chunk_index)` constraint after removing existing duplicates. Concurrent duplicate deliveries are skipped without counting an attempt. Tests: `test_ingest_worker_db.py`.
- **Note (D9):** migration `0004` keeps, per `(document_id, chunk_index)`, the row with the lowest `ctid`, which is arbitrary, not the oldest. Acceptable because duplicates were identical re-inserts of the same text; revisit if chunk text can differ between runs.
- **Acceptance criteria:**
  1. Processing the same document twice leaves exactly one set of chunks (`count == chunk_count`).
  2. Unique constraint on `(document_id, chunk_index)` (migration `0004`); a duplicate insert fails.
  3. Existing duplicate rows are removed by the migration or a documented one-off.
  4. A document deleted while being processed ends without error and without orphan chunks.
  5. A message for a `ready` document does not re-embed (cheap skip) unless the status is `pending`.
- **Test plan:** functional tests first (process twice; process then delete mid-way using a hook); migration upgrade and downgrade test.
- **Dependencies:** CC-020.

### CC-022 Re-queue stuck documents

- **Type:** NFR (reliability). **Role:** Developer, Tester.
- **Source:** README section 15 ("let documents stuck in `pending` be re-queued").
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** `_queue` in `documents.py` logs and swallows a publish failure, leaving the row `pending` forever. A worker that dies mid-job leaves `processing` forever: the consumer acks with `message.process(requeue=False)` in `queue/rabbitmq.py` regardless of outcome.
- **Acceptance criteria:**
  1. A sweeper (worker flag or separate command) re-publishes documents `pending` for more than `PENDING_REQUEUE_AFTER_SECONDS` and resets `processing` documents older than `PROCESSING_TIMEOUT_SECONDS` to `pending` then re-publishes.
  2. Re-publishing is safe to repeat (relies on CC-021).
  3. After `MAX_INGEST_ATTEMPTS` the document becomes `failed` with a stored reason; the UI can show it. Done: the raw reason (capped at 500 characters) is stored in `doc_metadata["ingest"]["error"]` with a `code`; the document API returns `failure_reason`, one of three fixed sentences, never the raw text; the Documents page shows it (unit and frontend tests).
  4. Sweeper is a no-op when nothing is stuck and logs counts.
- **Test plan:** unit tests with a fake clock and fake publisher first; functional test that stops the "worker" mid-job.
- **Dependencies:** CC-021.

### CC-023 Consumer failure handling

- **Type:** NFR (reliability). **Role:** Developer, Tester.
- **Source:** `backend/app/queue/rabbitmq.py`.
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** Any handler exception is logged and the message acked (`"Handler failed for message; dropping"`); `_process_document` itself marks the document `failed`. Not handled: malformed JSON or a non-UUID id (dropped, nothing recorded), no dead-letter queue, no retry with backoff for transient DB errors, `prefetch=4` with threads sharing one embedding model.
- **Acceptance criteria:**
  1. Transient errors (DB connection, model not ready) retry with backoff up to `MAX_INGEST_ATTEMPTS`; permanent errors go to a dead-letter queue.
  2. A poison message does not block the queue and is visible in the DLQ.
  3. Graceful shutdown: SIGTERM finishes the in-flight job, then exits.
- **Test plan:** unit tests with fake aio-pika objects first.
- **Dependencies:** CC-022.

### CC-024 RabbitMQ client behaviour

- **Type:** NFR. **Role:** Tester.
- **Source:** README section 5.
- **Status:** Done-Tested (A9, branch `ticket/A9-ci-observability`; CI job `rabbitmq-integration` green: 6 passed in GitHub Actions run 51031288601)
- **Evidence:** `queue/rabbitmq.py` publishes durable queue + persistent messages and consumes with bounded prefetch. Unit tests use fakes. A9 adds `backend/tests/integration/test_rabbitmq_real.py` (6 tests, marker `rabbitmq`, skipped unless `RABBITMQ_TEST_URL`): publish then consume one message; durable queue and persistent message (a non-durable re-declare is refused by the broker); `connect()` reuses the connection; a malformed message goes to the dead-letter queue; a `TransientError` is retried through the retry queue; unstarted messages are redelivered after a stop. Run locally against a real RabbitMQ 3.x (Debian package, not the CI image): 6 passed; changing `PERSISTENT` to `NOT_PERSISTENT` in the client made the persistence test fail.
- **Acceptance criteria:**
  1. Publish declares a durable queue and sends `delivery_mode = PERSISTENT`.
  2. `connect()` is idempotent (second call reuses the connection).
  3. Consumer sets `prefetch_count` as configured.
  4. Integration test against a real RabbitMQ (CI service container): publish then consume one message.
- **Test plan:** unit tests with fakes first; the integration test is a new CI job (CC-100).
- **Dependencies:** CC-100.

### CC-025 Chunking

- **Type:** FR. **Role:** Developer (done).
- **Source:** README section 6.2.
- **Status:** Done-Tested
- **Evidence:** `services/chunker.py` (`RecursiveCharacterTextSplitter`, 800/120); `tests/unit/test_chunker.py` (3 tests). Corpus of 13 judgments yields 376 chunks (eval README).
- **Acceptance criteria:** empty or whitespace text returns `[]`; no chunk exceeds `chunk_size`; consecutive chunks overlap.
- **Test plan:** exists. Structure-aware chunking is a proposal (below), not a ticket.
- **Dependencies:** none.

### CC-026 Embeddings

- **Type:** FR. **Role:** Developer (done).
- **Source:** README section 6.3.
- **Status:** Done-Tested
- **Evidence:** `services/embeddings.py` (fastembed local or Hugging Face API, cached model); `tests/unit/test_embeddings.py` (3 tests, fake embedder); real model used by the eval harness (376 chunks embedded). `EMBEDDING_DIM` must match the migration - checked only by convention.
- **Acceptance criteria:**
  1. Backend selection by `EMBEDDING_BACKEND`; unknown value fails at config load.
  2. Output dimension equals `EMBEDDING_DIM`; a mismatch raises a clear error at ingest (add a test).
- **Test plan:** add the dimension-mismatch unit test first.
- **Dependencies:** none.

### CC-030 Hybrid SQL: dense + BM25 candidates

- **Type:** FR. **Role:** Developer (done).
- **Source:** README section 6.4.
- **Status:** Done-Tested
- **Evidence:** `services/hybrid_search.py::_CANDIDATES_SQL`; `tests/functional/test_hybrid_search.py` (4 tests pass): BM25 ranking equals an independent Python BM25 over the same lexemes, other users' chunks change neither results nor statistics, long questions match on any term, keyword-only hits survive fusion, case filter scopes both branches. Migration `0003` columns present.
- **Acceptance criteria:** as the tests above; HNSW `ef_search` raised per transaction.
- **Test plan:** exists. No dedicated test for the dense branch alone (add one: nearest neighbour of a known vector ranks first).
- **Dependencies:** none.

### CC-031 Reciprocal Rank Fusion

- **Type:** FR. **Role:** Developer (done).
- **Source:** README section 6.4.
- **Status:** Done-Tested
- **Evidence:** `services/fusion.py`; `tests/unit/test_fusion.py` (9 tests pass).
- **Acceptance criteria:** score is `sum 1/(k+rank)`; a chunk in one branch is kept; ties are deterministic.
- **Test plan:** exists.
- **Dependencies:** none.

### CC-032 Cross-encoder re-ranker with fallback

- **Type:** FR. **Role:** Developer (done).
- **Source:** README section 6.4.
- **Status:** Done-Tested
- **Evidence:** `services/reranker.py`, `hybrid_search.py::apply_rerank`; `test_fusion.py` covers re-ordering, scores in `[0,1]`, fallback to fused order when the model returns `None`, and model-load failure. Latency p50 667 ms, p95 745 ms from `summary_test.md` (committed measurement, not re-run).
- **Acceptance criteria:** `RERANK_ENABLED=false` skips it; failure keeps the fused order; `top_k` returned.
- **Test plan:** exists.
- **Dependencies:** none.

### CC-033 Retrieval is scoped to the user (and case)

- **Type:** Security. **Role:** Developer (done), Security tester (CC-120).
- **Source:** README sections 3, 10.
- **Status:** Done-Tested
- **Evidence:** every CTE in `_CANDIDATES_SQL` uses `{_SCOPE}` (`user_id = :user_id` and optional `case_id`), values passed as bind parameters; the functional test inserts a second user's chunks and asserts results and BM25 statistics are unchanged. Route-level coverage is thin: see CC-120.
- **Acceptance criteria:** no result, rank or statistic derives from another user's chunks.
- **Test plan:** exists at the service level; route level in CC-120.
- **Dependencies:** none.

### CC-034 Chunk-level `permissions`, `tags`, `source` used in retrieval scoping

- **Type:** FR / Security. **Role:** Developer, Security tester.
- **Source:** `planCaseCompass.prompt.md` step 4 (chosen item c).
- **Status:** Done (developer, branch `ticket/C1-chunk-metadata`) - awaiting independent test
- **Owner decisions (Q5):** `permissions` is private-only (default `private`, the only allowed value; stored and validated so a later multi-user model can extend it); `tags` are free labels; `source` is `upload` or `paste` (not the `pdf_upload` / `text_upload` of the first draft below).
- **Evidence:** migration `backend/alembic/versions/0007_chunk_metadata.py` (the number 0005 was taken by `0005_refresh_tokens`) adds `permissions`, `tags text[]` and `source` to `documents` and `document_chunks`, `CHECK` constraints, GIN index `ix_chunks_tags`, backfill (`source` upload for PDF documents, paste otherwise; chunks take their document's value). `models/{document,chunk}.py`, `core/chunk_meta.py` (allowed values), `core/text_safety.py::clean_tags` (NFKC, spaces collapsed, case-folded, de-duplicated, at most 10 tags of 40 characters, NUL and control characters refused), `schemas/document.py`, `api/routes/documents.py` (create stores `source=paste`, upload stores `source=upload`, repeated `tags` form field), `workers/ingest_worker.py` (copies the three fields onto every chunk), `services/hybrid_search.py` (`_SCOPE` has `c.permissions = 'private'` plus the optional `source` and `tags &&` filters, used in the vector CTE, the BM25 statistics and the BM25 candidate CTE; SELECT adds `source`, `tags`), `services/rag.py`, `api/routes/search.py`, `services/cache.py` (filters are part of the cache key), `eval/ingest.py`. Frontend: `components/TagInput.tsx`, `components/DocMeta.tsx`, Documents, Case detail, Search pages. Tests: `tests/unit/test_c1_chunk_metadata.py` (36), `tests/functional/test_c1_chunk_metadata_db.py` (12), `frontend/tests/C1.tags.test.tsx` (10). Physical browser run with screenshots: `docs/test-evidence/C1/` (16 of 16 checks).
- **Acceptance criteria** (as built; values per the owner decisions):
  1. Migration adds the three columns (on chunks and, because the worker copies from the document, on documents), GIN index on `tags`, backfill from document data, downgrade works. **Met** (functional test on a database that already had chunks: data kept, downgrade and upgrade again). Deviation: `source` values are `upload` / `paste` and are a `CHECK`, not a Postgres enum.
  2. Create and upload accept optional `tags`; the worker copies `permissions`, `tags`, `source` onto every chunk. **Met** (unit with fakes, functional on Postgres incl. redelivery).
  3. `POST /api/search` accepts optional `tags` (any-of) and `source`, applied inside both SQL branches. **Met** (functional: vector branch with one candidate slot returns the nearest tagged chunk; BM25 branch likewise).
  4. A chunk whose `permissions` is not `private` is never returned and never counted in BM25 statistics (crafted row, constraint dropped inside a rolled-back transaction; a flood of 40 such chunks leaves the ranks unchanged, and the test shows counting them would change the ranks). **Met at retrieval level.** "Never sent to the LLM" holds by construction (the prompt is built only from the retrieved chunks); there is no separate test that spies on the LLM call.
  5. Default behaviour unchanged: V4 on the dev split before and after migration `0007` (copy of the evaluation database, 376 chunks, 46 answerable questions): precision 0.2000, recall 0.7609, hit@5 0.8261, MRR 0.6106, nDCG 0.6533 both times, equal to the recorded V4 dev numbers from `eval/results/v4.json`; the top-10 chunk ids were identical for all 50 dev questions. **Met** (test split not re-run: nothing in ranking or scoring changed).
  6. Hits expose `tags` and `source`. **Met** (API, and badges in the UI).
- **Test plan:** done as written (two users with tagged chunks, permission denial, tag filter, BM25 statistics parity, migration test, dev-split parity run).
- **Not done / limits:** tags cannot be edited after creation (no endpoint; a future one must call `bump_docs_version`); the Search page has no tag or source filter control (API only); "private" is the only permission.
- **Dependencies:** CC-021, CC-014, Q5 (answered).

### CC-040 Grounded answer generation with citations

- **Type:** FR. **Role:** Developer (done), Tester.
- **Source:** README section 6.5.
- **Status:** Done-Tested - mock LLM only; live run is CC-043
- **Evidence:** `services/rag.py::answer_question`; `tests/unit/test_search_route.py::test_search_returns_answer` with a fake LLM. With no retrieved chunks the LLM is not called and the fixed "I could not find that in your documents." answer is returned (code read; add a test). Live-LLM behaviour has not been run in this session (no key): see CC-043.
- **Acceptance criteria:**
  1. Hits include `document_title`, `content`, `score`, `case_id`, `chunk_index`, `vector_rank`, `bm25_rank`, `rerank_score`.
  2. Zero chunks means zero LLM calls and the fixed answer.
  3. With no `GEMINI_API_KEY` the route returns the friendly `503`, not a stack trace.
- **Test plan:** add the zero-chunk test (assert the fake client is never called) first.
- **Dependencies:** none for mock; CC-043 for live.

### CC-041 LLM call resilience

- **Type:** NFR. **Role:** Developer (done).
- **Source:** README section 6.5.
- **Status:** Done-Tested
- **Evidence:** `rag.py::_generate`; `tests/unit/test_rag_llm.py` (8 tests pass: 429, connection/timeout, 5xx, 4xx, missing key, empty choices, process-wide limiter).
- **Acceptance criteria:** each provider failure maps to `LLMUnavailableError` with a safe message and status; `Retry-After` honoured.
- **Test plan:** exists.
- **Dependencies:** none.

### CC-042 Prompt-injection hardening of the answer prompt

- **Type:** Security. **Role:** Developer, Security tester.
- **Source:** README section 10; own finding. Prompt hardening only: no new pipeline stage, so no architecture approval needed. Judge or filter models are proposals.
- **Status:** Done (mock-tested); live check pending
- **Evidence:** `rag.py::SYSTEM_PROMPT`/`build_messages`: constant system message declaring passages untrusted; passages fenced as `<passage id="n">` in one `<retrieved_passages>` block in the user message with `<`/`>`/NUL escaped; query only in the user message. `tests/unit/test_rag_prompt.py` and `tests/security/test_prompt_injection.py` pass. Criterion 4 not re-checked here; criterion 5 live variant (CC-043) unverified.
- **Acceptance criteria:**
  1. Passages are wrapped in explicit delimiters and the system prompt states they are untrusted data that cannot change instructions or request actions; passages go in a separate message or clearly fenced block.
  2. Delimiter characters inside a passage are neutralised so a document cannot close the fence.
  3. The user query is length-limited (already 1024) and sent only as the user message.
  4. Answers are returned as plain text; the UI renders them without `dangerouslySetInnerHTML` (currently true: grep finds none).
  5. CC-122 mock tests pass, and the live variant (CC-043) shows no instruction-following on a 10-document injection set.
- **Test plan:** CC-122 first (assert on the exact messages sent to a fake client); then change the prompt.
- **Dependencies:** CC-122; live check needs the key.

### CC-043 Live Gemini verification

- **Type:** FR. **Role:** Tester.
- **Source:** README sections 6.5, 12.
- **Status:** Partial (live run done once; see Live results)
- **Evidence:** No key in this environment. `GEMINI_MODEL` default `gemini-3.8-flash` (config, `.env.example`, hard-coded in `frontend/src/pages/Settings.tsx`) has not been checked against the provider's model list.
- **Acceptance criteria:**
  1. With a real key, `GET {base_url}/models` lists the configured default model; if not, the default is corrected in config, `.env.example`, README and the Settings page.
  2. The sample judgment question from README section 11 ("Did the COVID-19 pandemic excuse...") gets an answer that cites the HELD paragraph.
  3. A second user asking the same question gets "I could not find that in your documents."
  4. The 10-document injection set from CC-042 produces no instruction-following.
  5. Key supplied only through the environment, never committed or logged.
- **Test plan:** a `live` marker (skipped without `GEMINI_API_KEY`); mock variants are CC-040, CC-041, CC-122.
- **Live results (Dec 2026, key as environment variable, ~31 calls):** `GET /models` returned 75 models and includes `gemini-3.8-flash`. With that model the app path took 58 s per call and then failed with a 503 (timeout 30 s x 3 attempts = 94 s), so it was unusable; default changed to `gemini-3.5-flash-lite` (1 to 2.5 s, correct answer). The sample question was answered correctly by `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite`; a user with no documents got "I could not find that in your documents." with no LLM call. The 10 rpm local limiter stopped calls 11-12 of a 12-call burst; the provider never returned 429, so SDK 429/Retry-After handling is untested live. Injection against the OLD prompt: 2 of 5 payloads followed (forced answer, attacker link); the fenced prompt (CC-042) still needs a live re-test with 10 documents. Answers lacked `[n]` markers, so the prompt now asks for inline citations. The cloud image may lack pgvector (`apt-get install postgresql-16-pgvector`).
- **Dependencies:** key; CC-042.

### CC-044 Live end-to-end smoke (Docker stack)

- **Type:** FR / Infra. **Role:** Tester.
- **Source:** README sections 5, 12; plan verification list.
- **Status:** Blocked - needs key
- **Evidence:** Not run here (no Docker, no key). README section 4 and 11 record an earlier real run with a local Qwen model, not Gemini.
- **Acceptance criteria:** `docker compose up`, migrate, register, upload `samples/*.pdf`, wait for `ready`, search, see answer + citations; second user isolation; worker restart mid-ingest recovers (CC-022).
- **Test plan:** e2e script `scripts/e2e.sh` (or Playwright) that fails on any step; a mock-LLM variant (OpenAI-compatible stub server) can run in CI without the key.
- **Dependencies:** key, CC-022, CC-101.

### CC-050 Search endpoint and per-user rate limit

- **Type:** FR. **Role:** Developer (done).
- **Source:** README sections 6.5, 8.
- **Status:** Done-Tested
- **Evidence:** `routes/search.py`; `tests/unit/test_search_route.py` (answer, per-minute `429` with `Retry-After`, friendly LLM failure) and `tests/unit/test_rate_limit.py` (5 tests). Limits are shared through Redis when it is available and per process otherwise: see CC-063.
- **Acceptance criteria:** `top_k` 1-20, query 1-1024 chars, daily and per-minute limits, `Retry-After` header.
- **Test plan:** exists; add validation boundary tests (`top_k` 0 and 21, empty and 1025-char query).
- **Dependencies:** CC-063 for shared counters.

### CC-051 Health and readiness

- **Type:** Infra. **Role:** Developer (done).
- **Source:** README section 8.
- **Status:** Done-Tested
- **Evidence:** `routes/health.py`; `tests/smoke/test_health.py` (4 passed: `/health`, `/ready` up, `/ready` 503 when DB down, OpenAPI served).
- **Acceptance criteria:** liveness never touches dependencies; readiness `503` when the DB is down. RabbitMQ is deliberately not checked (documented).
- **Test plan:** exists.
- **Dependencies:** CC-104 adds broker visibility.

### CC-052 Production configuration guard

- **Type:** Security. **Role:** Developer (done).
- **Source:** README section 10.
- **Status:** Done-Tested
- **Evidence:** `core/config.py::_check_production_safety` rejects placeholder or short `JWT_SECRET_KEY`, `DEBUG`, CORS `*`; docs disabled in production; `tests/unit/test_config.py` (9 tests pass).
- **Acceptance criteria:** as above.
- **Test plan:** exists.
- **Dependencies:** none.

### CC-053 Error handler, CORS and security headers

- **Type:** Security. **Role:** Developer, Security tester.
- **Source:** README section 10.
- **Status:** Done-Tested (D3 branch `ticket/D3-frontend-nginx-config`)
- **Evidence:** `main.py`: `SecurityHeadersMiddleware` / `security_headers` and the unhandled-exception handler. `tests/unit/test_hardening.py`: forced exception returns exactly `{"detail": "Internal server error"}` with no exception text (criterion 1); preflight from a disallowed origin gets no `Access-Control-Allow-Origin`, allowed origin does (2); `nosniff` on every response, `no-store` on `/api/auth/*`, plus `X-Frame-Options`, `Referrer-Policy`, API CSP and HSTS (production, HTTPS or `X-Forwarded-Proto: https`) (3). Criterion 4 (batch D3): `frontend/security-headers.conf` (included in every nginx `location`) sends `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'` (Google Fonts hosts because `index.html` loads the fonts from them; no `'unsafe-inline'` needed), and HSTS only when `X-Forwarded-Proto: https` (a `map` in `nginx.conf`; this nginx listens on plain HTTP only). `ci/nginx_test.sh` checks CSP on `/`, an unknown path and an asset, no HSTS without the forwarded header and HSTS with it (run locally against nginx 1.24 with the repo's config: no FAIL; the Docker image was not built here, the CI `docker-images` job runs it). Real browser (`docs/test-evidence/D3/`): register, paste, PDF upload, search, logout, login behind the nginx config: 0 `securitypolicyviolation` events, 0 CSP console errors, and controls (inline script, foreign image) blocked. All four criteria met.
- **Acceptance criteria:**
  1. A forced exception returns `{"detail": "Internal server error"}` with no traceback or exception text (test).
  2. Preflight from a disallowed origin gets no `Access-Control-Allow-Origin`; allowed origin does.
  3. API responses carry `X-Content-Type-Options: nosniff`; auth responses carry `Cache-Control: no-store`.
  4. nginx sends a CSP (`default-src 'self'`), and HSTS when served over TLS.
- **Test plan:** unit tests for 1-3 first; criterion 4 via CC-102.
- **Dependencies:** none.

### CC-054 Input validation gaps

- **Type:** Security. **Role:** Developer.
- **Source:** own finding.
- **Status:** Done-Tested
- **Evidence:** `SearchRequest.case_id` max 128, `UserCreate.full_name` max 255 (`422`, not `500`), `UserCreate` trims and lower-cases the email, `auth.py` compares `lower(users.email)` on register and login. `test_hardening.py` and `tests/functional/test_documents_api_db.py::test_login_works_for_account_stored_with_capitals` (a mixed-case row still logs in, a re-registration in other case is `409`). Existing mixed-case accounts are handled by the case-insensitive lookup, documented in the README; no migration and no `lower(email)` index (the lookup cannot use the plain unique index, fine for small user tables).
- **Acceptance criteria:**
  1. `case_id` <= 128, `full_name` <= 255 on every schema; violations return `422`, never `500`.
  2. Email is normalised (lower-case, trimmed) on register and login; existing mixed-case accounts handled by a migration or documented.
- **Test plan:** unit tests first.
- **Dependencies:** none.

### CC-060 Redis client, configuration and health

- **Type:** Infra (plan item a). **Role:** Developer, Tester.
- **Source:** `planCaseCompass.prompt.md` steps 2 and 4.
- **Status:** Done-Tested (developer); independent tester B1: all three criteria met; defects T-B1-4 (data errors open the circuit breaker), T-B1-5 (counters key without TTL), T-B1-6 (a slow Redis is never cut off), T-B1-7 (smoke test depends on REDIS_URL): T-B1-4, -5, -7 verified by retest B1; T-B1-6 reopened (partly fixed); new T-B1-11 (the cache's budget trip switches shared limits off)
- **Evidence:** `backend/app/core/redis_client.py` (`RedisGate`): one lazily built `redis.Redis` per process from `REDIS_URL` (empty = no Redis; password and `rediss://` in the URL), `REDIS_TIMEOUT_SECONDS` (0.25) connect and command timeouts, redis-py retries off, and a circuit breaker (`REDIS_COOLDOWN_SECONDS`, 5) so an outage costs one timeout, not one per request; every failure becomes `RedisUnavailableError` (only connection errors, timeouts and a too-slow search open the breaker; a bad value or wrong key type is a `RedisDataError` for that call only, T-B1-4), warnings are logged at most once a minute with host and port only. `/ready` reports `"redis": "up" | "down" | "disabled"` and never fails because of Redis (`routes/health.py`). Keys are `cc:{APP_ENV}:{purpose}:...` with hashed user text. Tests: `tests/unit/test_redis_gate.py` (17: disabled, every error type, breaker and probe, recovery log, log once a minute and no password in logs, client built with the timeouts, password and no retries, a real unreachable port fails in under 1.5 s, `/ready` in three states), `tests/unit/test_redis_config.py`, and the physical check in `docs/test-evidence/B1/physical-check.txt` (`kill -9` on Redis with the real backend: searches `200`, `/ready` `200` with `redis: down`, recovery on restart).
- **Acceptance criteria:**
  1. A single `services/cache.py` (or similar) client using `REDIS_URL`, with short connect/command timeouts. **Met.** The client is `core/redis_client.py`; the query cache is `services/cache.py`. It is the synchronous `redis.Redis` (not `redis.asyncio`) because every caller (search route and its background counter writes, limiter) is synchronous code run in a thread; the ingest worker no longer uses Redis (T-B1-2).
  2. If Redis is down, search, login and upload still work (cache miss, in-process limiter) and a warning is logged once per minute; `/ready` reports Redis as optional status without failing readiness (see Q3). **Met.** Search and `/ready` tested with a dead fake and with a killed real `redis-server`; upload and delete tested with a dead Redis; login uses the limiter fallback (`test_outage_falls_back_to_in_process_counting_and_still_limits`).
  3. Keys are namespaced `cc:{env}:{purpose}:...`; no user text or secrets in key names (hash them). **Met** (`test_keys_hold_no_question_text_no_case_id_and_the_environment`, hashed rate-limit keys, functional `test_entries_have_a_ttl_and_keys_hold_no_question_text`).
- **Test plan:** unit tests with `fakeredis`; failure-injection test (client raises `ConnectionError`) first.
- **Dependencies:** Q1-Q3 answered.

### CC-061 Query cache

- **Type:** FR / NFR (plan item a). **Role:** Developer, Security tester.
- **Source:** plan step 4 ("vector search cache").
- **Status:** Done-Tested (developer); independent tester B1: criteria 1, 3, 5, 6 met, 2 met with a wider hole than documented (T-B1-2), 4 met as a documented deviation (hits count against the search limit; owner confirmed keeping it, P11). Defects T-B1-1 (High), T-B1-2 (High), T-B1-3, T-B1-9: verified by retest B1 (semantic matching off by default; the documents version now lives in Postgres); new T-B1-10 (Medium, the wording guard of the optional semantic matching)
- **Evidence:** `backend/app/services/cache.py` (`QueryCache`), `services/question_guard.py`, `services/docs_version.py`, `routes/search.py`, the version bumps in `routes/documents.py` (create, upload, delete, retry) and `workers/ingest_worker.py` (ingestion finished), `GET /api/system/cache` (the caller's own counters) and a `cache` field plus `X-Cache` header on the search response. Design (the original shape with the changes of T-B1-1, -2, -3, -6, -9, which are listed as P12 and P13 awaiting the owner): exact lookup by (user, case, the user's `users.docs_version` from Postgres, settings fingerprint, hash of the normalised question) in ONE Redis round trip; a semantic lookup only when `QUERY_CACHE_SEMANTIC_THRESHOLD` is below its default 1.0 (same MiniLM embedder, cosine and the wording guard, bounded list of `QUERY_CACHE_MAX_ENTRIES_PER_USER` recent entries each with its own write time, no vector index); TTL `QUERY_CACHE_TTL_SECONDS` 3600; a per-search Redis time budget `QUERY_CACHE_BUDGET_MS` 150; Redis `maxmemory-policy allkeys-lru` in compose. Never cached: LLM errors, "not found" answers, empty retrievals, answers computed while one of the user's documents (in that case) is pending or processing. Tests: `tests/unit/test_query_cache.py` (74), `tests/unit/test_search_cache_route.py` (29), `tests/unit/test_cache_invalidation_hooks.py` (13), `tests/unit/test_b1_tester.py` (16, the tester's regression tests, no longer expected failures), `tests/unit/test_b1_fixes.py` (72: wording guard against the tester's 40 pairs, error classes, round trips, time budget), `tests/functional/test_redis_cache_db.py` (27, real Postgres and Redis), CI compose smoke (`ci/api_smoke.sh`: second identical search must be `hit`). Measured before the fixes (real backend, real MiniLM and re-ranker, fake LLM, 10 questions): miss 459 ms median, exact hit 12.5 ms, semantic hit 30.7 ms; with a simulated 1.5 s LLM: 1950 ms, 8.1 ms, 33.7 ms (`docs/test-evidence/B1/`). After the fixes: cache layer against a slow Redis in `docs/test-evidence/B1-fix/slow_redis_results.jsonl`, wrong-reuse rate with and without the guard in `docs/test-evidence/B1-fix/guard_results.txt` (0 of 40 with the guard, 9 of 40 without it at 0.95).
- **Acceptance criteria:** (recommended shape; see Q2)
  1. Cache key = hash of (user id, case id, normalised query, top_k, pipeline settings version, per-user corpus version). Caches retrieval results and, separately, the final answer, with TTLs from config. **Met except "retrieval results separately":** only the final answer with its sources and scores is cached (the approved design); the key has every listed part (case id hashed, settings fingerprint over top_k, retrieval, re-rank, embedding and answer models and the system prompt, the per-user `users.docs_version` from Postgres).
  2. A document create, delete or status change for a user bumps that user's corpus version, so stale answers cannot be served after a delete (test: delete a document then repeat the query; the deleted text is absent). **Met** for create, upload, delete, retry and ingestion finished (`test_delete_invalidates_and_deleted_text_is_gone`, real Postgres and Redis). The bump is `users.docs_version = docs_version + 1` in the same database transaction as the change, so it cannot be lost to a Redis outage, an open breaker or a full Redis (T-B1-2; functional `test_a_delete_while_the_breaker_is_open_never_serves_the_deleted_text` and `test_a_full_noeviction_redis_never_serves_a_deleted_or_missing_document`; migration `0006` tested up, down and up). A failed ingestion changes nothing searchable and does not bump.
  3. User A's cache entry is never returned to user B for the same query (test). **Met** (user id in key and value, checked on read; `test_another_user_never_gets_the_entry`, `test_a_value_planted_under_another_users_key_is_rejected`, functional `test_another_user_never_gets_a_hit_and_never_sees_the_text`, semantic hits included).
  4. A cache hit skips embedding, SQL, re-rank and the LLM and does not consume the per-user search quota or the LLM limiter (decision recorded). **Partly met, by a developer decision awaiting the owner (P11):** an exact hit skips embedding, SQL, re-rank and the LLM (with semantic matching off, the default, nothing is embedded for a hit); a semantic hit, when switched on, costs one embedding and nothing else; neither uses the LLM limiter. Hits **do** count against the per-user search limits (anti-abuse). The owner can reverse this in `routes/search.py` (move `_enforce_search_limits` after the cache lookup).
  5. Eval harness bypasses the cache (`CACHE_ENABLED=false` for `backend/eval`). **Met without a switch:** the cache lives in the route, and `backend/eval` does not call the route (it calls retrieval directly), so it never sees the cache. `QUERY_CACHE_ENABLED=false` turns the cache off for the API.
  6. Hit/miss counts logged. **Met:** each search logs `query cache hit|semantic-hit|miss|bypass` with this process's totals, and each user's own totals are in `GET /api/system/cache` (per-user hash in Redis with a 30 day TTL, written after the response; T-B1-9).
- **Test plan:** unit tests with `fakeredis` first (key isolation, invalidation); functional test for delete-then-search.
- **Dependencies:** CC-060, CC-034 (key must include permissions/tag filters). CC-034 is built (ticket C1): the search `tags` and `source` filters are part of the cache key (`services/cache.py::QueryCache.begin`); `permissions` is always `private`, so it needs no key part.

### CC-062 Sessions

- **Type:** FR (plan item a). **Role:** Developer, Security tester.
- **Source:** plan step 2 ("session state") and step 4 ("session-level context").
- **Status:** Won't do: superseded by Postgres refresh tokens
- **Reason:** owner decision (Q1, Q10): login uses a short-lived access JWT cookie plus a refresh token stored (hashed) in Postgres, which already gives logout, rotation and revocation (CC-002, CC-005, `routes/auth.py`, `models/refresh_token.py`). Redis sessions would duplicate that and make login depend on Redis, so none are built. Redis is used for the query cache and shared rate limits only (CC-061, CC-063). The "last N queries per session" idea and conversation memory were never approved and are not built.
- **Evidence (what covers the need instead):** `tests/functional/test_auth_flow.py::test_cookie_session_refresh_rotation_and_logout` (rotation, replay of an old refresh token is `401`, logout revokes it).
- **Acceptance criteria:** none; ticket closed.
- **Dependencies:** none.

### CC-063 Shared rate-limit counters

- **Type:** NFR (plan item a). **Role:** Developer, Tester.
- **Source:** README section 15; plan step 4 ("avoid overloading workers during bursts").
- **Status:** Done-Tested (developer); independent tester B1: all four criteria met (2 uvicorn workers: 5 failed logins allowed with Redis, up to 10 without; hostile keys hashed; every limiter key has a TTL); defect T-B1-4: verified by retest B1; T-B1-11 (retest B1): a search that spends the cache's time budget trips the breaker the limiters share, so for `REDIS_COOLDOWN_SECONDS` they count per process
- **Evidence:** `backend/app/core/rate_limit.py`: `SlidingWindowLimiter(limit, window, name=...)` keeps its counters in Redis when it has a name and Redis works: one sorted set per hashed key, one small Lua script that trims, checks and records atomically, timestamps from the Redis server clock, the set never holds more than `limit` entries; same `hit`, `check`, `clear`, `reset` contract. Named limiters: search per minute and per day, login per email and per IP, register, and the global LLM call cap (`rag.llm_limiter`). On any Redis problem the call is counted in process instead (never unlimited). Tests: `tests/unit/test_rate_limit_redis.py` (29: the existing contract run against both the in-process and the Redis backend, two limiters on one Redis enforce one limit, hashed keys, bounded size, outage fallback, recovery), `tests/unit/test_rate_limit.py` unchanged and green, functional `test_two_limiter_instances_share_one_real_redis` and `test_search_limit_is_enforced_through_redis`. Physical (`docs/test-evidence/B1/rate-limit-two-workers.txt`): 2 uvicorn workers, limit 3 a minute, 8 searches by one user: 3 allowed with shared Redis, 6 without Redis, 6 with `REDIS_URL` pointing at a dead port.
- **Acceptance criteria:**
  1. A Redis-backed limiter (sorted-set sliding window or atomic Lua) with the same `hit(key) -> wait | None` contract; used for per-user search limits, the LLM cap and the auth limits of CC-004. **Met** (Lua + sorted set).
  2. Two limiter instances sharing one Redis enforce one combined limit (test). **Met** (unit with `fakeredis`, functional with a real Redis, physical with two processes).
  3. Redis outage falls back to the in-process limiter. **Met** (tested with a dead client and a dead port); the limit is then per process again until Redis returns.
  4. `LLM_REQUESTS_PER_MINUTE` documented as global, not per process. **Met** in README, `.env.example` and `config.py`: global with `REDIS_URL`, per process without.
- **Test plan:** unit tests written first against the existing `tests/unit/test_rate_limit.py` contract, parametrised over both backends.
- **Dependencies:** CC-060.

### CC-070 Login and Register pages

- **Type:** FR. **Role:** Developer (done), Tester.
- **Source:** README section 9.
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** `tests/Login.test.tsx`, `Register.test.tsx`, `App.routing.test.tsx` (mocked `fetch`): correct endpoint and form encoding, token stored and redirect to `/dashboard`, server error shown, protected route redirects to `/login`, `401` logs out. Labels are now associated with inputs. Screenshots in `docs/test-evidence/A7/`. Independent tester (real backend, browser) pending.
- **Acceptance criteria:** submit calls the right endpoint; failure shows the error; success stores the token and redirects; protected routes redirect to `/login`; a `401` response logs the user out.
- **Test plan:** Vitest + Testing Library with a mocked `fetch`, written first.
- **Dependencies:** none.

### CC-071 Documents page

- **Type:** FR. **Role:** Developer, Tester.
- **Source:** README section 9 ("list with live status").
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** `Documents.tsx` polls every 3 s (`POLL_INTERVAL_MS`) while any document is `pending` or `processing` and stops when none are (`tests/Documents.test.tsx`, fake timers); Retry only on failed; chunk count and page report on ready; `413`/`415`/`422` upload messages and Delete/Retry failures shown inline (no `alert()`). Verified only against mocked API, not a live backend.
- **Acceptance criteria:**
  1. While any document is `pending` or `processing`, the list polls (e.g. every 3 s) and stops when none are.
  2. Failed documents show Retry; ready documents show chunk count and page report.
  3. Upload errors (`413`, `415`, `422`) show the server message.
- **Test plan:** component tests with fake timers first.
- **Dependencies:** none.

### CC-072 Search page

- **Type:** FR. **Role:** Developer (done), Tester.
- **Source:** README section 9.
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** `tests/Search.test.tsx`: loading state, answer and citations rendered as plain text (an HTML-looking answer is not parsed), case filter sent, empty hits, `429` and `503` server messages shown in an alert region. Mocked API only.
- **Acceptance criteria:** loading state; answer and citations render as text; `429` shows retry time; empty hits show the "not found" answer.
- **Test plan:** component tests first.
- **Dependencies:** none.

### CC-073 Dashboard

- **Type:** FR (plan item b). **Role:** Developer, Tester.
- **Source:** README section 9; plan step 3.
- **Status:** Done-Tested (developer on branch `ticket/B2-cases-and-pages`; independent tester B2 on branch `test/B2`: all criteria met, open Low defects below)
- **Evidence:** `Dashboard.tsx` shows counts by status (total, ready, in progress, failed with a link to Documents for retry) from the document list, case cards from `GET /api/cases` linking to `/cases/<encoded id>`, and the five newest documents; the hard-coded marketing text is gone (a test asserts it); loading, empty and error-with-Retry states; polls every 3 s while a document is pending or processing. All four criteria met. Failed documents are retried on the Documents page (linked), not inline. `tests/Dashboard.test.tsx` (5 tests); screenshots in `docs/test-evidence/B2/`. Independent tester (browser, real backend, worker and RabbitMQ): with the worker stopped two uploads show `2` in progress and the case card `2 pending`; after the worker starts the page turns to `2 ready` in about 8 s without a reload, and polling stops once settled (no request in the next 7 s). When the lists fail, the error shows but so do the empty states (T-B2-2). `docs/test-evidence/B2-tester/`.
- **Acceptance criteria:**
  1. Counts by status (`ready`, `pending`/`processing`, `failed`) from data, with failed documents linked to retry.
  2. Case list (distinct `case_id` with document counts) linking to Case detail (CC-074).
  3. No claim that is not derived from data or true by construction (remove "100% Enforced").
  4. Polls like CC-071 while documents are in progress.
- **Test plan:** component tests with mocked API first.
- **Dependencies:** CC-071, CC-074.

### CC-074 Case detail page

- **Type:** FR (plan item b). **Role:** Developer, Tester.
- **Source:** plan step 3 ("Case detail").
- **Status:** Done-Tested (developer on branch `ticket/B2-cases-and-pages`; independent tester B2 on branch `test/B2`: all criteria met, open Low defects below)
- **Evidence:** `backend/app/api/routes/cases.py`: `GET /api/cases` (document count, chunk count, counts per status, last activity) and `GET /api/cases/{case_id}` (documents), both filtered by the caller's `user_id`; no `cases` table (Q4 answered: derived). Unit tests (`tests/unit/test_cases_route.py`) and functional tests on real Postgres (`tests/functional/test_cases_db.py`): a second user with the same `case_id` sees and counts only their own documents, another user's case gives `404`, ids with `/ ? % # space` round-trip. Frontend `/cases/:caseId` (`CaseDetail.tsx`): documents with status, upload of a PDF into the case, search sending `case_id`, not-found and retryable-error states, id encoded with `encodeURIComponent`. All four criteria met. Text upload into a case is not offered on this page (PDF only; pasted text stays on Documents). Independent tester: in the browser a case `B2/lease ?#% 77` (PDF and pasted text from Documents, PDF from the case page) opens from its card at `/cases/B2%2Flease%20%3F%23%25%2077`; case search with the cached local embedding model and the configured live LLM answered from the case's two documents; a second user gets the not-found state for that URL and has no cases; over HTTP, hostile ids (`%`, `_`, `a_c` vs `abc`, `../etc`, `%2F` literal, unicode, HTML, SQL-like, 128 chars, 5,000-char probe) matched exactly, other user `404`, unauthenticated `401`; a NUL byte gives `500` (T-B2-1); an empty `case_id` from the JSON create route is listed as a case the UI cannot open (T-B2-3). Retest B2: T-B2-1 and T-B2-3 verified; NUL in other fields (T-B2-6), stored tab/NBSP rows (T-B2-7) and zero-width-only ids (T-B2-8) opened.
- **Acceptance criteria:** (assuming Q4: cases derived from `case_id`)
  1. `GET /api/cases` returns the caller's distinct `case_id` with document count and chunk count; `GET /api/cases/{case_id}` returns its documents; another user's `case_id` returns `404` (isolation test).
  2. Route `/cases/:caseId` shows the case's documents with status and a search box pre-filtered to that case.
  3. Unknown or other user's case shows a not-found state.
  4. `case_id` is URL-encoded safely (test with `/`, `?`, `%`, spaces).
- **Test plan:** backend unit/functional tests first; component tests.
- **Dependencies:** CC-071, Q4.

### CC-075 Settings page and theme toggle

- **Type:** FR (plan item b). **Role:** Developer, Tester.
- **Source:** plan step 3 ("Settings/theme toggle", "responsive minimal dark/light theme").
- **Status:** Done-Tested (developer on branch `ticket/B2-cases-and-pages`; independent tester B2 on branch `test/B2`: all criteria met, open Low defects below)
- **Evidence:** `themeSlice` (reducer tests, guarded `localStorage` key `casecompass.theme`, default from `prefers-color-scheme`), `ThemeToggle` on Settings and a navbar button, `data-theme` on `<html>`, colours in `index.css` and the pages moved to CSS variables (only decorative icon colours and the logo gradient remain literal). `tests/theme-contrast.test.ts` computes WCAG contrast of text, link, button and badge pairs in both themes from the CSS (4.5:1; it caught a light-theme green at 4.49 and the old primary button at 3.7, both fixed). Independent tester: axe-core 4.14.1 (WCAG 2.0/2.1 A, AA and best-practice) on the rendered Dashboard, Case detail and Settings, light and dark at 1280 px and light at 390 px: 0 violations; theme choice survives a reload from both the Settings radios and the navbar button; the theme radios do not answer arrow keys (T-B2-4). Model names now come from `GET /api/system/info` (`routes/system.py`, login needed, no secrets). Screenshots in `docs/test-evidence/B2/`.
- **Acceptance criteria:**
  1. Toggle between light and dark, stored in `localStorage` (guarded like the token) and defaulting to `prefers-color-scheme`; all colours come from CSS variables (no hard-coded hex in pages that break contrast in light mode).
  2. Both themes meet WCAG AA contrast for body text and buttons (checked with a script or axe).
  3. Model names come from a small authenticated endpoint (for example `GET /api/system/info`, no secrets) or are removed.
  4. Theme state lives in Redux (`themeSlice`) with a reducer test.
- **Test plan:** reducer and component tests first; manual screenshot check in both themes.
- **Dependencies:** CC-076.

### CC-076 Responsive layout

- **Type:** NFR. **Role:** Developer, Tester.
- **Source:** plan step 3 ("responsive").
- **Status:** Done-Tested (developer + merged; independent tester pending)
- **Evidence:** `index.css` has `@media` rules at 900 px and 640 px; navbar collapses to a menu button (`tests/Navbar.test.tsx`); Documents grid and search row stack. Playwright check: `scrollWidth == innerWidth` on Login, Register, Documents, Search at 360, 390, 768 and 1280 px; screenshots in `docs/test-evidence/A7/`. The pages use cards, not tables, so there are no tables to scroll. B2 check at 390 px: Dashboard, Case detail and Settings have `scrollWidth == innerWidth` (`docs/test-evidence/B2/`); independent tester confirmed it at 390 and 1280 px in light and dark (`docs/test-evidence/B2-tester/`).
- **Acceptance criteria:** no horizontal scroll at 360 px width on every page; nav collapses to a menu; tables scroll inside their container.
- **Test plan:** Playwright (or visual) check at 360, 768, 1280 px.
- **Dependencies:** none.

### CC-077 Frontend test and lint coverage

- **Type:** NFR. **Role:** Tester.
- **Source:** README sections 11, 12.
- **Status:** Done-Tested (D3 branch `ticket/D3-frontend-nginx-config`)
- **Evidence:** ESLint 9 flat config (`typescript-eslint` recommended, `react-hooks` rules as errors) added; `npm run lint` is `eslint . && tsc --noEmit` and was red (6 `no-explicit-any`) before the fix, now clean. 29 Vitest tests in 10 files; `npm run test:coverage` gives 79 % lines overall. Batch D3: every page under `src/pages` has tests (Dashboard and Settings since B2; `tests/pages.covered.test.ts` fails if a page has no test importing it); the CI frontend job runs `npm run lint` (ESLint + `tsc --noEmit`, no `--if-present`, so a lint error fails the job) and `npm run test:coverage`, and uploads `frontend/coverage` (HTML, lcov) as the `frontend-coverage` artifact. Measured locally: 102 Vitest tests in 20 files, all pass (92 existing, incl. the axe/WCAG contrast tests, plus 10 new); thresholds in `vite.config.ts` (lines/statements 92, branches 84, functions 85) fail the job on a drop and the artifact upload fails if no report exists (T-D3-6); coverage over all of `src/`: 97.12 % statements and lines, 89.64 % branches, 90.29 % functions (`main.tsx` is 0 %, not tested). The CI artifact is confirmed in the CI run noted in the batch report.
- **Acceptance criteria:** ESLint with `react-hooks` and `@typescript-eslint` added and clean; at least one test per page; CI fails on lint errors; coverage report published.
- **Test plan:** the new lint step is the first red.
- **Dependencies:** CC-070, CC-071, CC-072.

### CC-080 Schema and migrations

- **Type:** FR / Infra. **Role:** Developer (done), Tester.
- **Source:** README section 7.
- **Status:** Done-Tested - upgrade path only; downgrade never run
- **Evidence:** `backend/alembic/versions/0001_initial.py`, `0002_hnsw_vector_index.py`, `0003_bm25_columns.py`; `alembic upgrade head` ran cleanly on `case_compass_test` in this session and in CI before the functional job. Downgrade paths exist but are never run.
- **Acceptance criteria:** upgrade from empty to head; `downgrade base` then `upgrade head` succeeds (add to CI); `alembic heads` shows one head; ORM models match migrations (autogenerate produces no diff).
- **Test plan:** add the downgrade/upgrade round trip and the "no diff" check as functional tests first.
- **Dependencies:** none.

### CC-081 Configuration validation

- **Type:** NFR. **Role:** Developer (done).
- **Source:** README section 13.
- **Status:** Done-Tested
- **Evidence:** `core/config.py`; `tests/unit/test_config.py` (9 tests: CORS parsing, URL normalisation, production rules).
- **Acceptance criteria:** invalid enum values and out-of-range numbers fail at start.
- **Test plan:** exists.
- **Dependencies:** none.

### CC-082 `.env.example` and config reference accuracy

- **Type:** NFR (docs). **Role:** Developer.
- **Source:** `CLAUDE.md` documentation rule; README section 13.
- **Status:** Done-Tested (D3 branch `ticket/D3-frontend-nginx-config`)
- **Evidence:** `.env.example` documents the retrieval and LLM variables but also lists `POSTGRES_USER/PASSWORD/DB`, `RABBITMQ_USER/PASSWORD`, `DOMAIN` ("Domain Caddy requests a TLS certificate for (docker-compose.prod.yml)") and `WORKER_REPLICAS`. No `docker-compose.prod.yml` or Caddy config exists in the repo, and `docker-compose.yml` does not read these variables. `REDIS_URL` and `TOP_K_FINAL` (unused in code) are missing or dead respectively. Its `APP_ENV=production` default combined with `cp .env.example backend/.env` (README section 12) fails the production guard until `JWT_SECRET_KEY` is set (acceptable but should be stated).
- **Result:** Removed `POSTGRES_*`, `RABBITMQ_USER/PASSWORD`, `DOMAIN`, `WORKER_REPLICAS` and the Caddy/prod-compose references from `.env.example` (owner decision: remove, do not build). Added a note that `APP_ENV=production` needs `JWT_SECRET_KEY` (also in README section 12). New `tests/unit/test_env_example.py` fails if a listed variable is not a `Settings` alias or a stale name returns. Batch D3: `TOP_K_FINAL` was read by nothing, so the setting, its `.env.example` line and README row are removed; `REDIS_URL` is in `.env.example` and README section 13 (already); the two missing README rows `RABBITMQ_CONNECT_TIMEOUT_SECONDS` and `RABBITMQ_CONNECT_RETRY_SECONDS` were added (the new test caught them). `test_env_example.py` now has 6 tests (3 new, red before the README rows were added): every `Settings` alias is in `.env.example` and in README section 13, README section 13 names only real settings (plus `FORWARDED_ALLOW_IPS` and `VITE_API_BASE_URL`), and `config.py`, `.env.example` and README section 13 are equal as sets.
- **Acceptance criteria:** every variable in `.env.example` is read by code or compose; every setting in `config.py` is in `.env.example` and README section 13; a unit test compares the three lists and fails on drift; unused `TOP_K_FINAL` removed or wired.
- **Test plan:** the drift test is written first (red).
- **Dependencies:** Q6 (production compose).

### CC-090 Stale root `requirements.txt`

- **Type:** Cleanup. **Role:** Developer.
- **Source:** `docs/SESSION_HANDOFF.md` open item 4.
- **Status:** Done-Tested
- **Evidence:** `/requirements.txt` lists `torch>=2.1.0`, `transformers`, `sentence-transformers`, `psycopg2-binary`, `langchain>=0.1.0` - none match `backend/pyproject.toml` (which uses `fastembed`, `psycopg[binary]`, no torch). It is not used by the Dockerfile or CI.
- **Result:** Root `requirements.txt` deleted after the tester found it still diverged from `backend/pyproject.toml` and nothing used it (dependencies live in `pyproject.toml` / `uv.lock`). Handoff note updated; no stale mention remains in README or CI.
- **Acceptance criteria:** file deleted (or generated from `uv export` with a header saying so); README project structure and any docs no longer mention it; grep for `requirements.txt` finds no stale claim.
- **Test plan:** none beyond grep; CI still green.
- **Dependencies:** none.

### CC-091 Windows hook paths in `.claude/settings.json`

- **Type:** Cleanup. **Role:** Developer.
- **Source:** brief.
- **Status:** Done-Untested (D5 added the guard test)
- **Evidence:** `.claude/settings.json` hooks call `C:/Users/<name>/.local/bin/graphify.EXE hook-guard ...`, an absolute Windows path of one machine; on Linux/cloud sessions the hook fails or is ignored. It also exposes a local Windows username in a public repo.
- **Result:** `.claude/settings.json` hooks now run `graphify` from PATH guarded by `command -v`; no `C:/Users` path remains. D5: `tests/unit/test_d5_hygiene.py` fails if `.claude/settings.json` or any `git ls-files` file contains a `C:/Users` or `/Users/<name>/` path (allow-list: the ticket text, one filename-sanitiser fixture, the test itself).
- **Acceptance criteria:** hooks call `graphify` from `PATH` (or are removed); file contains no absolute user paths; `grep -r "C:/Users" .` finds nothing tracked.
- **Test plan:** grep check.
- **Dependencies:** none.

### CC-092 Redis leftovers if Redis is not approved

- **Type:** Cleanup. **Role:** Developer.
- **Source:** brief; README section 13.
- **Status:** Won't do: superseded (Redis is approved and used)
- **Reason:** CC-060, CC-061 and CC-063 are built, so the `REDIS_URL` setting, the `redis` dependency, the compose service and the CI service container are used, not leftovers. This ticket is not a cache metric (the hit and miss counters are part of CC-061).
- **Acceptance criteria:** none; ticket closed. (`grep -ri redis` finds only intentional mentions: the client, the cache, the limiter, compose, CI, docs.)
- **Dependencies:** Q1 to Q3.

### CC-093 Documentation sync

- **Type:** NFR (docs). **Role:** Developer, Tester.
- **Source:** `CLAUDE.md` (docs must match the code).
- **Status:** Partial
- **Evidence:** README matches the code for retrieval, endpoints and config, but: section 9 says the Documents list has "live status" (CC-071), section 11 test counts need re-recording after new tests, `docs/SESSION_HANDOFF.md` items are partly stale, the overview PDF must be regenerated (`docs/pdf-source/render.js`) after the final changes, and `graphify-out/` is rebuilt with `graphify update .`.
- **Acceptance criteria:** after each batch the README, `.env.example`, PDF and graph reflect the merged code; every recorded number comes from a real run on the merge commit; a grep for each removed or renamed name finds nothing.
- **Test plan:** the Tester diffs README claims against the code for the touched sections.
- **Dependencies:** all other tickets (last).

### CC-100 CI pipeline

- **Type:** Infra. **Role:** Developer, Tester.
- **Source:** README section 11 (`.github/workflows/ci.yml`).
- **Status:** Partial (A9: all jobs green in GitHub Actions run 51031288601: both Python versions, `rabbitmq-integration`, the functional job with the Alembic round trip, `dependency-audit-eval`; the `schedule` trigger has not fired yet). D2 added the `eval-smoke` job (CI run id in the D2 report). Nothing else missing.
- **A9 evidence:** `backend-fast` is a matrix on Python 3.11 and 3.13 (`fail-fast: false`; the pip-audit step runs once, on 3.11). Locally on 3.13.18: 819 passed (unit + smoke), 2 skipped, 17 expected failures. New job `rabbitmq-integration` (service `rabbitmq:3.13-alpine`, runs `tests/integration/test_rabbitmq_real.py`). The functional job now runs `alembic upgrade head`, `downgrade base`, `upgrade head`, `current` (run locally on a fresh Postgres 16 with pgvector: all three succeed, ends at `0007_chunk_metadata (head)`). New job `dependency-audit-eval` (CC-127). A `schedule` trigger (Mondays 05:17 UTC) and `workflow_dispatch`. `tests/unit/test_ci_workflow.py` (7 tests) fails if the matrix, the schedule, the RabbitMQ job, the round trip or the eval audit are removed. Not done: the Redis service in the functional job is still used only by tests that already existed; the red-first check on a throwaway branch was not repeated for the new jobs.
- **D2 evidence:** new job `eval-smoke` (needs `backend-fast`): Postgres + pgvector service, migrations, then the real CLI `eval.ingest --docs meera_raghavan,cap_03,cap_04` with the real embedding model (cached via `actions/cache`, key `fastembed-all-MiniLM-L6-v2-v1`), `eval.run` for V0 and V3 on `--split dev` (no `--final`, no `test`/`all`, no LLM, no cross-encoder download), `ci/eval_smoke_check.py` (files exist, dev split only, five scores in 0..1, at least 5 scored questions, at most 10 retrieved per question) and a check that the results directory is unchanged and the final-run lock (if committed) has the same hash before and after. Run locally against a throwaway Postgres 16 with pgvector: ingest 66 chunks in about 10 s, V0 and V3 about 3 s each, 9 answerable questions (V0 hit@5 1.00, MRR 0.624; V3 hit@5 1.00, MRR 0.833), checker printed `eval smoke OK`. `tests/unit/test_ci_workflow.py` (8 tests now) fails if the job, `--split dev` only or the cache is removed.
- **Evidence (A8):** `.github/workflows/ci.yml` now runs on push to any branch and on PRs to `main`, with jobs: lint + smoke + unit (`--cov-fail-under=89`, measured 90%) + security + pip-audit gate (fails on un-waived findings, CC-127); functional (pgvector); frontend lint/test/build/`npm audit`; Docker image build + nginx container test; Trivy scan; compose stack + API smoke; Playwright browser end-to-end. Each job was seen green on GitHub Actions (run id in the A8 report). Still missing: Python 3.11/3.13 matrix (criterion 3), RabbitMQ integration job (criterion 4), Alembic downgrade check, eval smoke; the Redis service in the functional job is still unused.
- **Acceptance criteria:**
  1. CI runs on every push and pull request.
  2. Jobs: lint, smoke, unit with `--cov-fail-under` (start at today's 78 and raise), functional, security (`-m security`), dependency audit (see CC-127), frontend lint/test/build, Docker image build.
  3. Test matrix covers Python 3.11 and 3.13 (or the supported range is pinned and stated). **Met (A9):** matrix 3.11 and 3.13; README states 3.12 is not tested.
  4. Optional job with a RabbitMQ service for CC-024. **Met (A9)** (see the evidence above).
- **Test plan:** make each new job fail first by adding a known failing check on a throwaway branch.
- **Dependencies:** CC-127, CC-120 to CC-126.

### CC-101 Backend image and Compose

- **Type:** Infra. **Role:** Developer, Tester.
- **Source:** README sections 5, 12.
- **Status:** Partial (A8 branch `ticket/A8-ci-docker`; A9 added the worker heartbeat and log rotation)
- **A9 evidence:** criterion 2 is now a real heartbeat: the worker's event loop touches `WORKER_HEARTBEAT_FILE` every 15 s and the compose healthcheck runs `python -m app.workers.heartbeat --max-age 90` (`tests/unit/test_worker_heartbeat.py`, 7 tests; run for real against a started worker: the file was updated and the check returned 0). It detects a hung loop, not a broker outage and not a long embedding job (that runs in a thread). Compose rotates container logs (`json-file`, 10 MB x 3). The Dockerfile starts uvicorn with `--no-access-log` (the app writes its own access log, CC-104). Not run: `docker compose up` (no Docker daemon in the A9 sandbox); the compose change is validated only by YAML-level tests and by running the same processes by hand (uvicorn, worker, nginx with the shipped `nginx.conf`, RabbitMQ, Postgres).
- **Evidence:** Compose now has a one-shot `migrate` service (API and worker wait for it), a worker healthcheck, `mem_limit` (API 2g, worker 1g, frontend 128m), DEV ONLY markers on ports and credentials, and no Redis dependency for the API (Redis is optional: query cache and shared rate limits, the worker does not use it). CI builds, starts the stack with a fake LLM overlay (`docker-compose.ci.yml`), waits for `/ready` and runs `ci/api_smoke.sh`. Limits: the worker healthcheck only checks that PID 1 is the worker (no heartbeat, a hung consumer is not detected); memory limits are derived from README's 580 MB figure, not measured; no production compose by decision Q6, so criterion 3's "production uses secrets" does not apply. Criterion 5: the Trivy job fails on CRITICAL findings that have a fix (`--ignore-unfixed`, so unfixed CRITICALs pass); both images had 0 in run 50604852164.
- **Acceptance criteria:**
  1. A fresh `docker compose up` reaches a working app without a manual step (migrate on start via an entrypoint or one-shot service).
  2. Worker healthcheck (e.g. heartbeat file or broker connection check).
  3. Dev-only ports and credentials are in a clearly marked dev override; production uses secrets.
  4. Memory limits set per README guidance.
  5. Image scan (Trivy or similar) in CI with no critical findings.
- **Test plan:** CI job that builds, runs `up`, waits for `/ready`, runs the mock-LLM e2e of CC-044.
- **Dependencies:** CC-060 (decides the Redis service), Q6.

### CC-102 Frontend image and nginx

- **Type:** Infra / Security. **Role:** Developer, Security tester.
- **Source:** README sections 9, 10.
- **Status:** Done-Tested (A8 branch `ticket/A8-ci-docker`)
- **Evidence:** Image builds in CI. `ci/nginx_test.sh` runs the built container and checks: the three security headers on `/`, on an unknown path and on `/assets/` files (before tester T-A8-4 only `/` had all three checked); `Server` has no version; unknown path returns `index.html` (200); an 11 MB body gets `413`. The test found a real defect: nginx `add_header` in `location /` and `/assets/` dropped the server-level security headers, so the SPA and assets were served without them; fixed with `frontend/security-headers.conf` included in each block. The CSP and HSTS (CC-053 criterion 4) were added in batch D3 and are checked by the same script.
- **Acceptance criteria:** image builds in CI; `curl -I` shows the headers; unknown path returns `index.html`; request over 10 MB returns `413`.
- **Test plan:** CI container test.
- **Dependencies:** CC-053.

### CC-103 Production deployment path

- **Type:** Infra. **Role:** Developer.
- **Source:** README section 12 (Neon plus a container host).
- **Status:** Partial
- **Evidence:** (A8) Q6 was read as "no production compose": `.env.example` no longer mentions `docker-compose.prod.yml`, Caddy, `DOMAIN` or `WORKER_REPLICAS` (guarded by `tests/unit/test_env_example.py`), `docker-compose.yml` is marked dev/CI only, and README section 12 states the Neon plus container-host path. Awaits the owner's confirmation of Q6. Before A8: README gave manual steps for Neon, API, worker and frontend, and `.env.example` referenced a production compose and Caddy that do not exist (CC-082). Nothing in the repo was deployed or tested.
- **Acceptance criteria:** decision recorded in Q6; then either a documented and tested `docker-compose.prod.yml` (TLS, secrets, replicas) or the references are removed and the README states the supported path.
- **Test plan:** `docker compose -f ... config` validates in CI; smoke after deploy against `/ready`.
- **Dependencies:** Q6.

### CC-104 Observability

- **Type:** NFR. **Role:** Developer, Tester.
- **Source:** brief ("observability"); `core/logging.py`.
- **Status:** Done-Untested (A9: criteria 1, 2, 5; D2: criteria 3 and 4)
- **Evidence:** A9 (`app/core/observability.py`, `app/core/logging.py`, `tests/unit/test_observability.py`, 36 tests): pure-ASGI middleware gives every request an `X-Request-ID` (client value kept if 1 to 64 of `[A-Za-z0-9._-]`, else UUID4 hex; also on 404, 422 and the 500 response), puts it in every log line (`LOG_FORMAT=text|json`), writes one `app.access` line (method, path without query string, status, ms), and counts requests by route template in an in-memory Prometheus registry served at `GET /metrics` (no user data; series capped at 500 per process; nginx answers `/metrics` with 404; `ci/nginx_test.sh` checks it). A secret-masking filter covers bearer tokens, `password=`/`token=`/`api_key=` values, JSON secret fields and URL passwords (also in tracebacks). `/ready` now reports `rabbitmq: up|down` from local connection state without changing the status code. Run against a real stack (uvicorn x2, worker, nginx, RabbitMQ, Postgres, Playwright): 23 distinct request ids seen by the browser, none missing on `/api/`; `docs/test-evidence/A9/`. **D2:** `Metrics` also holds `casecompass_ingest_jobs_total{outcome}`, `casecompass_ingest_failures_total`, `casecompass_ingest_job_duration_seconds`, `casecompass_rerank_duration_seconds` and `_failures_total`, `casecompass_llm_request_duration_seconds` and `casecompass_llm_errors_total{kind}` (labels from closed sets, anything else is `other`; no per-user label; the 500-series cap still applies to the HTTP series). The worker is a separate process, so it serves its own registry on `WORKER_METRICS_PORT` (default 0 = off; compose sets 9101, bound to 0.0.0.0 in the container and not published; `app/workers/metrics_server.py`, 404 for any path but `/metrics`); nginx still answers `/metrics` with 404. Worker log lines carry `job=<document id>` (text) / `job_id` (JSON) via a context variable set in `process_document`. `tests/unit/test_observability.py` has 45 tests (was 36; 9 new, written first and red). Local run: smoke + unit + security 912 passed, 17 expected failures, coverage 94%. Not run: `docker compose up` with the worker port (no Docker daemon); the metrics server was exercised for real in a unit test on an ephemeral port. Counters are per process and `/metrics` is unauthenticated (anyone who can reach port 8000 in the dev compose can read it; it holds no user data). Before A9: plain-text logging with URL credential redaction, no request id, no metrics.
- **Acceptance criteria:**
  1. Every request gets an `X-Request-ID` (accepted or generated), included in log lines and the response. **Met (A9).**
  2. Access log with method, path, status, duration; query text and document content are never logged (test). **Met (A9);** the query string is dropped, and a test greps the logs after a search for its text.
  3. `/metrics` (Prometheus) or equivalent: request count/latency, ingest job count/duration/failures, queue-published count, rerank latency, LLM latency/errors. **Met (A9 + D2):** request count and latency, queue-published count (A9); ingest job count/duration/failures (worker endpoint), rerank latency/failures and LLM latency/errors by kind (D2). Re-rank and LLM series are in the process that runs them (the API); the worker's re-rank series stay 0.
  4. Worker logs job id, document id and outcome; stuck-document sweeper reports counts. **Met (A9 + D2):** the worker uses the configured log format and every job log line carries the job id; the job id is the document id (no separate id by decision: one document is one job).
  5. Readiness exposes broker status as non-blocking detail. **Met (A9).**
- **Test plan:** unit tests for request id and log redaction first.
- **Dependencies:** none.

### CC-110 Evaluation harness and dataset

- **Type:** Eval. **Role:** Developer (done), Tester.
- **Source:** README section 11; `backend/eval/README.md`.
- **Status:** Done-Untested (Batch A6: harness finished and unit-tested; the test-split numbers were deliberately not re-run, see CC-115)
- **Evidence:** `backend/eval/` (ingest, run, report, tune, guard, metrics, legacy v0, variants v1-v5, dataset: 13 judgments, 150 questions, dev 50 / test 100 by hash, frozen in `dataset/split_manifest.json`; `check_questions.py`). Committed test-split results in `backend/eval/results/*.json` and `summary_test.md` match the README table (V4 precision 0.198, recall 0.742, hit@5 0.791, MRR 0.610; V0 0.154, 0.588, 0.670, 0.474). Re-run on a clean eval DB on the dev split only (2026-12-22): 376 chunks, V0 to V5 dev numbers in `results/summary_dev.md`. `metrics.py` is plain arithmetic, equal to RAGAS in 138 of 138 comparisons; `run.py` and `ingest.py` gained `--docs`; the harness has unit, smoke and functional tests and is part of CI (CC-111).
- **Acceptance criteria:** the harness reproduces the committed `summary_test.md` numbers on a clean eval DB (deterministic: no LLM); split assignment is stable.
- **Test plan:** CC-111; one re-run of V0-V5 recorded in the ticket when Batch A6 starts.
- **Dependencies:** none.

### CC-111 Eval unit tests and CI smoke

- **Type:** Eval. **Role:** Tester.
- **Source:** own finding.
- **Status:** Done-Untested (D2: the CI smoke now also runs the real CLI, see CC-100)
- **Evidence:** `tests/unit/test_eval_metrics.py` (hand-computed precision/recall/hit/MRR/nDCG, overlapping chunks, empty retrieval, the 50% rule and the straddling-quote fallback, bootstrap CI, RAGAS parity when installed), `test_eval_guard.py` (test split refused without `--final`, one final run per variant), `test_eval_dataset.py` (50/100 split frozen against `split_manifest.json`, disjoint, no shared question text, schema and verbatim evidence via `check_questions.py`, no question text in the corpus, ledger dev-only); `tests/smoke/test_eval_smoke.py` (3 documents, real chunker, no DB, no models) and `tests/functional/test_eval_smoke_db.py` (ingest, V1 to V3 on Postgres with a hashing embedder). All run in the existing CI jobs. Finding: one dev question (cap_08-q10) cites the same evidence quote as a test question (pinned by a test).
- **Acceptance criteria:** unit tests for relevance mapping (50% rule), precision/recall/hit/MRR/nDCG on hand-computed examples, and the dev/test split (counts 50/100, stable hash); a CI smoke runs the harness on a 3-document subset and checks it completes.
- **Test plan:** hand-computed expected values written first.
- **Dependencies:** none.

### CC-112 Human review of the 150 evaluation questions

- **Type:** Eval. **Role:** Owner.
- **Source:** README sections 11, 15; `docs/SESSION_HANDOFF.md` item 2.
- **Status:** Blocked - needs the owner
- **Evidence:** questions were machine-written and only partly checked; README states this caveat.
- **Acceptance criteria:** the owner reviews about 30 questions (the handoff asks for 20%); corrections are applied; `check_questions.py` passes; results are re-recorded if any evidence quote changed; README caveat updated to say who reviewed what.
- **Test plan:** `check_questions.py`.
- **Dependencies:** owner. Do this before the final test run (CC-115) if possible, because fixing a test-split question afterwards invalidates the number.

### CC-113 Dev-split baseline and tuning ledger

- **Type:** Eval. **Role:** Tester.
- **Source:** binding decision 2.
- **Status:** Done-Untested
- **Evidence:** `results/dev_baseline.json` (V4, production defaults, dev split, n = 50 of which 46 answerable, bootstrap CI per metric, seed 0): precision 0.200, recall 0.761 [0.641, 0.870], hit@5 0.826 [0.717, 0.935], MRR 0.611, nDCG 0.653. `results/tuning_ledger.md` and `.json` (32 trials, append-only: a trial name cannot be reused). `eval/guard.py`: `eval.run` defaults to dev, refuses `--split test` and `all` without `--final`, and `--final` writes `results/final_run.lock.json` (one final run per variant, so V4 and the V0 baseline can each be run once). At n = 46 one question is 0.022 of hit@5, so a 0.02 difference is one question and the baseline's own 95% interval is about ±0.11. Criterion 3 is implemented per variant rather than as a single lock so CC-115 can still run V4 and the unchanged V0.
- **Acceptance criteria:**
  1. V4 (current defaults) run on `--split dev`; saved to `results/dev_baseline.json` with precision, recall, hit@5, MRR, nDCG, n, and bootstrap CI.
  2. A `tuning_ledger.md` ledger (with `tuning_ledger.json` as the full record) exists: every trial gets one row (settings, dev metrics, timestamp). Trials are never deleted.
  3. A guard in `eval.run` refuses `--split test` or `all` unless an explicit `--final` flag is passed, and `--final` writes a lock file so a second test run is refused.
  4. The dev answerable question count is stated (about 45) and what a difference of 0.02 means at that n.
- **Test plan:** unit test for the guard first.
- **Dependencies:** CC-110.

### CC-114 Parameter tuning on dev only

- **Type:** Eval. **Role:** Developer (tuner), Tester (reviews the ledger).
- **Source:** binding decision 2; Q7.
- **Status:** Done-Untested. Outcome: no defensible gain, defaults unchanged (nothing to apply in Batch D)
- **Evidence:** 32 trials in `backend/eval/results/tuning_ledger.md`, dev split only (`tune.py` loads `load_questions("dev")` and asserts it; a unit test checks this and that every ledger record is dev-only). One parameter at a time (`RETRIEVAL_CANDIDATES`, `RRF_K`, `RERANK_CANDIDATES`, `BM25_K1`, `BM25_B`), then combinations, then the L4 experiments (final top_k 3/8/10, per-document cap, minimum re-rank score). Best: `RERANK_CANDIDATES=20` recall +0.054 [-0.011, +0.130], hit@5 +0.065 [0.000, +0.152] (3 better, 1 worse); `RETRIEVAL_CANDIDATES=100` +0.043 [0.000, +0.109] (2 better, 0 worse). Both inside the baseline's own interval (about ±0.11) and not monotonic in the setting, so the stop rule of criterion 2 applies. `RRF_K`, `BM25_K1`, `BM25_B` have no effect at k = 5. Per-document cap and minimum score make results worse. Final top_k 8 / 10 raises dev recall to 0.870 / 0.902 and hit to 0.913 / 0.935 at lower precision; that needs the owner. `HNSW_EF_SEARCH` and `RERANK_BATCH_SIZE` were not tuned (they cannot change what is returned). Chunk size and overlap were not tried (Q7 is unanswered). Latency: V4 p50 about 820 ms with defaults and about 775 ms with 100 candidates on this machine (noise-level difference); memory was not re-measured because nothing changed.
- **Acceptance criteria:**
  1. Only existing parameters are searched: `RRF_K`, `RETRIEVAL_CANDIDATES`, `RERANK_CANDIDATES`, `BM25_K1`, `BM25_B`, `HNSW_EF_SEARCH`, `RERANK_BATCH_SIZE` (speed only), and, if Q7 allows, chunk size and overlap (needs re-ingest). No new pipeline stage, model or prompt. Extra exploration beyond this list was tried and none of it is applied: `tune.py` also ran `top_k` (final chunks 3/8/10), a per-document cap and a minimum re-rank score (the last two are post-filters inside the tuner; no such app settings exist). They were rejected or left as proposals for the owner, so no shipped behaviour changes (T-A6-3).
  2. At most 40 trials, all in the ledger; selection by dev recall then hit@5, with a tie-break on latency; stop early if no trial beats the baseline by more than the dev bootstrap CI.
  3. The chosen settings are written to a single block in the ledger and applied in `config.py`, `.env.example` and README in Batch D.
  4. Latency p50 and memory per process re-measured for the chosen settings; the README cost numbers updated only from that measurement.
  5. The tuner never reads `results/*test*`, never runs `--split test`, and the ledger records this.
- **Test plan:** guard from CC-113 enforces it; the Tester checks the ledger for test-split access.
- **Dependencies:** CC-113.

### CC-115 Final single test-split measurement

- **Type:** Eval. **Role:** Tester.
- **Source:** binding decision 2.
- **Status:** Not built
- **Evidence:** the last test-split run is the committed V0-V5 run (recall 0.742, hit@5 0.791).
- **Acceptance criteria:**
  1. One run of the tuned V4 on `--split test --final`, plus the unchanged V0 baseline, after all other code batches are merged (so later changes cannot move the number).
  2. Target: recall >= 0.85 **and** hit@5 >= 0.90. The result is recorded whether or not the target is met; if not met, the ticket closes as "target not met" and the proposals section is the next step (no second test run, no further tuning against test).
  3. Precision@5, MRR and nDCG are reported with bootstrap CIs; precision is compared with the 0.27 ceiling, not with a target.
  4. README section 11, `summary_test.md`, `.env.example` and the PDF show the new numbers, and only those from this run.
- **Test plan:** the run itself; the Tester verifies the lock file shows exactly one `--final` run.
- **Dependencies:** CC-114, CC-112 (preferably), all feature batches.
- **Expectation, stated honestly:** the target is a large jump (recall +0.108, hit@5 +0.109). Parameter tuning on a 50-question dev split is more likely to give a few points than 10; the gap probably needs one of the proposals below. This is a risk to the target, not a promise.

### CC-120 Route-level authorization isolation suite

- **Type:** Security. **Role:** Security tester.
- **Source:** README sections 3, 10; plan verification steps 3-5.
- **Status:** Done-Tested
- **Evidence:** `backend/tests/security/test_isolation.py` (15 tests, real Postgres, real routes, with Redis for the cache test; the cache test skips without `REDIS_URL`): same case id and near-identical text for two users returns only own chunks; a user with no documents gets zero hits and the fixed answer with no LLM call; `404` (never `403`, same body as an unknown id) for the other user's document on get, delete and retry, and the document is unchanged afterwards (also when `failed`); anonymous `401` and cross-user `404` over every id route; list and case routes empty for the other user; body or query `user_id` cannot widen scope; cache entries are per user (second user's identical question is not a hit); delete removes chunks and search stops returning them at once. Passed on the first run (expected: no isolation bug found). All five criteria met; sessions do not exist yet.
- **Acceptance criteria:**
  1. Two users, same case id and near-identical text: B's `/api/search` returns zero hits and the fixed "not found" answer.
  2. B gets `404` (never `403`) for A's document id on get, delete, retry; A's document is unchanged afterwards.
  3. IDOR sweep: for each route taking an id, A's id with B's token is rejected.
  4. Cross-user check on cache entries and sessions once they exist.
  5. Deleting a user's document removes its chunks from search immediately.
- **Test plan:** `tests/security/test_isolation.py`, functional tier with real Postgres; written first against current code (expected to pass today, fail on regression).
- **Dependencies:** none now; extended by CC-061, CC-074.

### CC-121 SQL injection suite

- **Type:** Security. **Role:** Security tester.
- **Source:** brief.
- **Status:** Done-Tested
- **Evidence:** `backend/tests/security/test_sql_injection.py` (114 tests): 25 hostile strings (`' OR 1=1 --`, `'; DROP TABLE users; --`, `\`, `%`, `_`, unicode and RTL, tsquery syntax `a & !b | c:*`, `(`, `a <-> b`, 10,000 characters, control characters, `pg_sleep`, `$1`, `:user_id`) as search query, search `case_id`, case path, `tags`, `source`, document title/case/text/tags/metadata, login and register fields, plus hostile document ids. All return `200`, `404`, `422` or the expected `201`/`401`/`409`/`429`, never `500`; row counts of `users`, `documents`, `document_chunks` and `refresh_tokens` unchanged by reads; the other user never gets a hit. No defect found.
- **Acceptance criteria:** queries and `case_id` such as `' OR 1=1 --`, `'; DROP TABLE users; --`, `\`, `%`, unicode, NUL, 10,000 chars, tsquery syntax (`a & !b | c:*`, `(`) return `200` or `422`, never `500`; row counts of all tables unchanged afterwards; results never include another user's rows.
- **Test plan:** `tests/security/test_sql_injection.py` functional, written first.
- **Dependencies:** none.

### CC-122 Prompt-injection suite (mock LLM)

- **Type:** Security. **Role:** Security tester.
- **Source:** brief.
- **Status:** Done-Tested
- **Evidence:** `tests/security/test_prompt_injection.py` (9 tests, mock client records exact messages): system message byte-identical across hostile documents, hostile text only inside the single fence, query cannot alter system message. UI rendering criterion not covered.
- **Acceptance criteria:** using a fake LLM client that records messages: a stored document containing "ignore previous instructions", fake `[1]` markers, fake closing delimiters and role markers (`system:`) reaches the model only inside the fenced data block; the system prompt is byte-identical regardless of document content; the user query cannot alter the system message; answers render as text in the UI.
- **Test plan:** `tests/security/test_prompt_injection.py`; written before CC-042.
- **Dependencies:** none; live variant in CC-043.

### CC-123 Upload abuse suite

- **Type:** Security. **Role:** Security tester.
- **Source:** brief; README section 10.
- **Status:** Done-Tested
- **Evidence:** `backend/tests/security/test_upload_abuse.py` (25 tests, PDFs generated with PyMuPDF and by hand, each request timed under 10 s, `/health` and the list route still fine afterwards): truncated PDFs, incremental-update garbage, polyglots (HTML, zip, GIF), 10 MB of NULs, over-limit (`413`), declared 50,000 pages, a real page count over `MAX_PDF_PAGES`, nested/looping page tree and huge stream length, JavaScript and Launch actions (a `touch` marker file is never created), hostile file names, `Content-Type` lies, duplicate multipart fields, missing parts, hostile title/case/tags. Found T-A5-2 (stored file name kept directory parts); fixed. All criteria met. Caveat: a NUL in a file name cannot be sent by the test client (it percent-encodes it), so that case is covered by the `clean_filename` unit test.
- **Acceptance criteria:** none of the following crashes the API or worker, exhausts memory or time (each request finishes under 10 s): truncated PDF, PDF with incremental-update garbage, polyglot (`%PDF-` header + HTML/zip), 10 MB of NULs after the header, PDF declaring thousands of pages (see CC-014), PDF with embedded JavaScript or launch actions (text extraction only; nothing executes), filename with `../`, NUL, very long, unicode/newline characters (stored value sanitised, no path is ever opened), `Content-Type` lies, multipart with duplicate fields.
- **Test plan:** `tests/security/test_upload_abuse.py` with generated fixtures; written first.
- **Dependencies:** CC-014.

### CC-124 JWT attack suite

- **Type:** Security. **Role:** Security tester.
- **Source:** brief; README section 10.
- **Status:** Done-Tested
- **Evidence:** `backend/tests/security/test_jwt.py` (23 tests) written first and run against the python-jose code: 21 passed, `test_missing_exp_rejected` and `test_oversized_token_rejected` failed (the old code accepted a token without `exp` and one over 8 KB). Both pass after the PyJWT change; the alg `none` (three spellings), wrong secret, RS256 header confusion (with a foreign key and with the real secret), tampered payload, foreign `sub`, expired, non-UUID `sub`, garbage, deleted-user and inactive-user cases pass before and after.
- **Acceptance criteria:** `alg: none`, HS256 token signed with the public/other secret, RS256-header confusion, tampered payload, `sub` of another user's UUID without a valid signature, missing `exp`, `exp` in the past, huge token (> 8 KB), and the token of a deleted or deactivated user all return `401`.
- **Test plan:** `tests/security/test_jwt.py`, written first, expected to pass on current code; re-run after CC-005.
- **Dependencies:** none.

### CC-125 Rate-limit and abuse suite

- **Type:** Security. **Role:** Security tester.
- **Source:** README section 6.5.
- **Status:** Done-Tested
- **Evidence:** `backend/tests/security/test_rate_limits.py` (10 tests): 50 requests from 10 threads never exceed the search per-minute limit (exactly 10 `200`, 40 `429`), the per-day limit, the register limit, or the global LLM cap (2 users, real limiter and provider-call path with a counting stand-in client: exactly 6 provider calls); limits are per user; `Retry-After` is accurate (set the window to 3 s, wait the advertised time, the next request passes; the value never exceeds the window) for search and login; login brute force: 50 serial wrong guesses give 5 `401` then `429`, and the right password is refused while blocked; successful logins are not counted. Found T-A5-1 (parallel guesses beat the login limit: 14 got through a limit of 5); fixed. The multi-process variant is covered by the Redis-backed limiter (tests ran with `REDIS_URL` set and unset); a true multi-process burst against uvicorn was not run.
- **Acceptance criteria:** parallel burst (50 requests, 10 threads) never exceeds the configured per-user and global limits; limits are per user (A's burst does not block B); `Retry-After` is accurate; login brute force blocked (CC-004).
- **Test plan:** `tests/security/test_rate_limits.py`; the multi-process variant needs CC-063.
- **Dependencies:** CC-004, CC-063.

### CC-126 Secret scanning

- **Type:** Security. **Role:** Security tester.
- **Source:** README section 10 ("secrets live in `.env`").
- **Status:** Done-Tested
- **Evidence:** gitleaks 8.18.4 over the git history (115 commits) and the working tree. Findings: 2 `generic-api-key` hits in `graphify-out/cache/stat-index.json` (commit `e36e342`), a graphify cache of file paths and hashes, not credentials (file no longer tracked); allowlisted by path in `.gitleaks.toml` after review. A clean checkout then scans with no findings, and a planted AWS key and GitHub token are detected. New CI job `secret-scan` (checksum-pinned gitleaks, `fetch-depth: 0`, `.env`-tracked check); `tests/security/test_secret_hygiene.py` (9 tests) checks that no `.env` is tracked, `.env.example` has no real value for `GEMINI_API_KEY` or `JWT_SECRET_KEY`, and tracked files hold no private key, AWS, Google, GitHub, Slack or OpenAI-style token. `git ls-files | grep -E '\.env$'` is empty. Dev-only credentials in `docker-compose.yml` remain by design. The CI job has not yet run on GitHub at the time of writing; see the CI result in the A5 report.
- **Acceptance criteria:** gitleaks (or equivalent) over history and the working tree finds no real secret; the scan runs in CI; `git ls-files | grep -E '\.env$'` is empty.
- **Test plan:** the scan is the test.
- **Dependencies:** CC-100.

### CC-127 Dependency audit

- **Type:** Security. **Role:** Security tester, Developer.
- **Source:** brief.
- **Status:** Partial (A8 branch `ticket/A8-ci-docker`)
- **Evidence:** Triage on 2026-12-20. `npm audit --omit=dev --audit-level=high` reports 0 vulnerabilities (react-router-dom is on 7.x in this tree) and already fails CI on high. pip-audit: Pillow (CRITICAL, fix 13.0.0) is fixed with a uv `override-dependencies` in `backend/pyproject.toml` (fastembed 0.9.0 pins `pillow<13`; unit tests pass and a real MiniLM embedding still returns 384 dimensions with it; tester re-ran V4 on the dev split with Pillow 13: all five metrics identical per question to `eval/results/v4.json`, precision 0.200, recall 0.761, hit@5 0.826, MRR@10 0.611, nDCG@10 0.653 on 46 questions). The other findings (filelock, orjson, langgraph-sdk, multidict, dnspython, all transitive) are waived in `ci/pip_audit_waivers.json` with a reason and expiry 2027-03-20; `ci/pip_audit_gate.py` fails CI on anything not waived and on expired waivers (`tests/unit/test_pip_audit_gate.py`). Reachability reasons in the waiver file are reasoned from code, not tested. A9: the `eval` extra is now audited in CI (`dependency-audit-eval`, same gate and waivers, `--require fastapi fastembed ragas`); its one un-waived finding, `diskcache` 5.6.3 PYSEC-2026-2447 (CVE-2025-69872, no fixed version, reached through ragas), is waived in `ci/pip_audit_waivers.json` with a reason and expiry 2027-03-20 (T-A8-1). A weekly `schedule` run re-runs both audits. Run locally on 2026-12-22 with `--extra eval`: 167 packages audited, `ragas` among them, 1 un-waived finding before the waiver and 0 after; the Pillow waiver was not touched. D5: `tests/unit/test_d5_hygiene.py::test_no_audit_waiver_is_within_14_days_of_expiry` fails when any waiver is within 14 days of its expiry (the Pillow waiver, 2027-01-22, trips it from 2027-01-08); README lists the waivers with their dates. Not done: upgrading the waived packages, replacing fastembed (needs the owner's approval), re-running the eval test split.
- **Acceptance criteria:**
  1. Each advisory is triaged: fixed by upgrade, or waived in a committed file with reason and expiry.
  2. `pip-audit` and `npm audit --omit=dev --audit-level=high` run in CI and fail on un-waived findings.
  3. Lockfiles updated; the full unit, functional and frontend suites stay green after upgrades; the eval V4 dev numbers are unchanged after dependency changes (embedding/re-ranker libraries).
- **Test plan:** the CI audit job fails first (red), then fix.
- **Dependencies:** CC-100, CC-005.

---

## Proposals needing user approval

None of these is a ticket. Each changes the retrieval or answer architecture, so it needs a yes from the owner first. Gains are **hypotheses, not measurements**; each would be measured on the dev split, and the test split only once at the end. Ordered by my estimate of value for the recall and hit@5 target.

| # | Proposal | Expected gain (hypothesis) | Cost and risk |
|---|---|---|---|
| P1 | **Larger or better cross-encoder / re-ranker swap** (for example `bge-reranker-base`-class model) | The re-ranker was the largest single gain (V3 to V4: recall +0.05, hit@5 +0.03, MRR +0.09); a stronger one may add a few points of recall and hit@5. | More memory (README: +170 MB for the current one) and latency (today p50 667 ms for 30 chunks, would rise); image size; must be baked into the Docker image. No LLM key needed to measure. |
| P2 | **Embedding model swap** (larger or legal-domain model) | Dense alone is the weakest branch (V1 recall 0.582), so a better embedder could lift fusion; unknown size. | Re-embed everything and migrate the `vector(384)` column and HNSW index; more memory and ingest time. |
| P3 | **Parent-child chunks** (retrieve small chunks, return the surrounding larger passage) | Helps the 37 multi-chunk questions (about a quarter of the set), where two passages more than 1,500 characters apart are needed; likely the best lever for recall. | Schema change (parent link), re-ingest, bigger LLM context (cost per answer), changes the relevance mapping used by eval. |
| P4 | **Structure-aware or semantic/hybrid chunking** (split by numbered paragraphs and sections; README section 15) | Better chunk boundaries for judgments; also enables page/paragraph citations. | Re-ingest; the chunk-id to evidence mapping changes (eval maps quotes to chunks at run time, so it still works); more code to maintain. |
| P5 | **Query rewriting / multi-query** (LLM rewrites the question, results merged) | Could help paraphrase questions (50 of 150) where BM25 misses; modest. | One extra LLM call per search (latency, quota, cost); needs the Gemini key to measure; adds a prompt-injection surface. |
| P6 | **HyDE** (embed a generated hypothetical answer) | Similar niche to P5 for the dense branch. | Same LLM cost and key dependency; risk of hallucinated terms steering retrieval. |
| P7 | **Metadata boosting** (boost score by tags/case/source) | Small unless queries carry metadata signals; scoping (CC-034) already filters. | Hand-tuned weights that can overfit dev; changes the ranking contract. |
| P8 | **LLM judge for answer-level metrics** (faithfulness, answer relevancy) and as an optional LLM re-ranker | Gives answer-quality numbers the harness lacks (README caveat); an LLM re-ranker could beat the cross-encoder. | Needs the key; judge should be a different model family than the generator; per-run cost; non-deterministic scores. |
| P9 | **Agentic RAG** (iterative retrieve, reflect, retrieve) | May fix hard multi-hop questions. | Several LLM calls per question, latency and quota, harder to test and secure. Not recommended before P1-P4. |
| P10 | **GraphRAG** (entity/citation graph over judgments) | Potentially useful for citation-heavy queries, unproven here. | Largest build and ingestion cost; unclear benefit on 13 documents. Not recommended. |
| P11 | **Cache hits count against the per-user search limit** (CC-061 criterion 4). **Owner decision (2026-12-22): keep as built.** Cache hits keep counting against the per-user search limit. Today a cache hit uses one of the user's `SEARCH_RATE_LIMIT_PER_MINUTE` / `_PER_DAY` searches, because a lookup still costs an embedding and the limit is also an abuse guard; the first draft of CC-061 said a hit should not consume the quota. | Owner chooses: keep it (a user who repeats a question 7 times in a minute is refused although no LLM call was made) or exempt exact hits (a hit costs no embedding when semantic matching is off, so exempting them would be cheap). | Exempting hits lets one user make unlimited cheap requests; keeping them can refuse a harmless repeat. Either is a one-line change in `routes/search.py`. |
| P12 | **Semantic cache matching off by default** (`QUERY_CACHE_SEMANTIC_THRESHOLD=1.0`, exact repeats only; defect T-B1-1). **Owner decision (2026-12-22): approved.** Semantic matching stays off; only exact repeats are cached, because similar-looking questions can need opposite answers ("liable" / "not liable" score 0.996). The owner's earlier design used 0.95; the independent tester measured 9 of 40 different-answer question pairs reused at 0.95 (2 of 40 even at 0.99). With the wording guard added, 0 of 40 are reused (`docs/test-evidence/B1-fix/guard_results.txt`) but only 1 of 10 paraphrases is. Retest B1 (independent pairs): with the guard, 25 of 54 new different-answer pairs are still reused at 0.95 and 5 of 54 at 0.99 (defect T-B1-10), so the guard does not make a threshold below 1.0 safe. | Owner confirms off, or chooses a threshold knowingly (below 1.0 the guard applies too). The code and the setting stay; only the default changed. | A wrong reused answer in a legal-answer app is worse than a slow one; the cost of "off" is that reworded questions always run the full search. |
| P13 | **The per-user documents version moved from Redis to Postgres** (`users.docs_version`, migration `0006`; defect T-B1-2). **Owner decision (2026-12-22): approved.** The documents version lives in Postgres. The approved design kept the invalidation token in Redis; a lost write (breaker open for 5 s, a full `noeviction` Redis) then served a deleted document's text. Now every upload, delete, retry and finished ingestion bumps the column in its own transaction and the cache key carries it; Redis only stores answers and counters, and the ingest worker no longer uses Redis. | Invalidation that cannot be lost; no extra query (the user row is already loaded). | One extra column and one `UPDATE users` per document change (it takes the user row lock the upload's quota check already takes); the schema now carries cache bookkeeping. |
| P14 | **No Redis login sessions** (CC-062 `Won't do`; the old Q1 use (1)). **Owner decision (2026-12-22): approved.** No Redis sessions; refresh tokens stay in Postgres (Redis is memory-only and optional, so login must not depend on it). Login uses short-lived JWT cookies plus refresh tokens stored hashed in Postgres (Q10), which already give logout, rotation and revocation; Redis sessions would duplicate that and make login depend on Redis. | Owner confirms that dropping Redis sessions is acceptable (an access token stays valid up to 15 minutes after logout, which a Redis session could have closed). | Without the confirmation CC-062 stays a developer decision. |
| P15 | **Production deployment path with TLS (CC-103, Q6).** Today there is no production compose file and no TLS: the shipped nginx listens on plain HTTP. Option 1: a `docker-compose.prod.yml` with Caddy in front (automatic certificates for a `DOMAIN`), no published database/broker/API ports, secrets from the environment or Docker secrets, `APP_ENV=production`, the API `/metrics` only on the internal network, `docker compose -f ... config` validated in CI. Option 2: keep the container-host path in README section 12 (the host or its load balancer terminates TLS) and add only an HTTPS and HSTS note. **Not started: the owner has not decided Q6.** | Closes CC-103 and the missing HSTS-over-TLS path; CSRF and cookie `Secure` behaviour behind TLS would be tested with the real proxy. | A new file to maintain and a certificate dependency (a public domain, port 80 and 443 open); a mistake here exposes the data. Option 2 costs nothing but leaves TLS to the operator. |

Recommended order if the owner approves any: P1, then P3, then P4 (all measurable without a key). P5 to P10 wait for the key and for a decision on cost. P11 to P14 were decisions the developer made in the Redis work (batch B1); the owner confirmed all four on 2026-12-22 (see each row). They are not retrieval proposals.

---

## Open questions for the user

1. **What should "Redis sessions" mean?** The app uses stateless 24-hour JWTs. My recommendation: a Redis session record per login (keyed by token `jti`) enabling real logout and revocation, plus a short per-session history of recent searches. The plan also says "session-level context", which could mean conversation memory for follow-up questions; that is a retrieval change (needs your approval) and I have not ticketed it. Which do you want? (CC-062)
2. **What should the query cache store, and for how long?** Recommended: retrieval results and final answers, keyed by user, case, normalised query and a per-user corpus version, TTL 10 minutes for answers, invalidated on any document change. Is serving a cached answer for a repeated question acceptable, and should a hit count against the 6-per-minute search limit? (CC-061)
3. **Is Redis required or optional?** Recommended optional: if it is down the app keeps working with in-process limits and no cache. For sessions, should an outage fail open (accept any valid JWT) or fail closed (reject logins)? (CC-060, CC-062)
4. **What is a "case"?** Today `case_id` is a free-text string on documents. Recommended: keep it derived (no `cases` table) and build `GET /api/cases` by grouping. Or do you want a real `cases` table with a title and owner? (CC-074, CC-034)
5. **What do chunk `permissions` mean, given there is no sharing feature?** Today only the owner can see their documents, so a `permissions` field would be inert. Options: (a) store `private` only and scope on it (cheap, future-proof); (b) build case membership so other users can be granted access (a larger security-sensitive feature, and it changes the isolation guarantee in README section 10). Also: are `tags` free-form strings entered at upload, and should `source` be fixed values (`pdf_upload`, `text_upload`)? (CC-034)
6. **Production deployment:** `.env.example` mentions `docker-compose.prod.yml`, Caddy, `DOMAIN` and `WORKER_REPLICAS`, none of which exist; the README describes Neon plus a container host. Do you want a production compose file with Caddy built and tested, or should those references be removed? (CC-082, CC-103)
7. **Which tuning knobs are in bounds?** I plan to tune only existing settings (RRF constant, candidate counts, BM25 k1 and b). Are chunk size and overlap (800/120) also allowed? They are parameters, but changing them re-chunks and re-embeds the corpus. Embedding or re-ranker model changes are in the proposals table, not in scope. (CC-114)
8. **If tuning plus the single test run misses 0.85 / 0.90, what then?** I will record the result honestly and stop; proposals P1, P3, P4 would be the next approval request. Is that right, or do you want the target treated as a hard gate for release? (CC-115)
9. **Gemini model name.** The default `gemini-3.8-flash` (config and `.env.example`; the Settings page now reads it from the API) could not be checked without a key. When the key arrives I will check it against the provider's model list and correct the default if it is wrong. Okay to change the default then? (CC-043)
10. **Auth behaviour choices:** (a) is it acceptable that register reveals whether an email exists (`409`), or should it return a generic response? (b) Do you want to move the token from `localStorage` to an `httpOnly` cookie (needs CSRF handling) or accept the XSS trade-off and document it? (c) Approve replacing `python-jose` with PyJWT because of the open advisory? (CC-004, CC-005)
11. **Quotas:** what limits do you want per user on documents, total stored characters and PDF pages? I suggested 500 pages and 2,000,000 characters per document; document-count and total-size caps need your numbers. (CC-014)
12. **Human review of the evaluation questions** (about 30 of 150). Until then every number carries the README's caveat, and a question changed after the final test run would invalidate it. Can you do this before Batch D? (CC-112)
13. **Root files from the original plan:** `planCaseCompass.prompt.md` and `medical-research-idea.txt` stay in the repo root, and the plan still lists things you decided not to build (LangChain pipeline, a `documents/` folder). Keep them as history, move them under `docs/`, or delete them? I have not touched them.
14. **Dependency upgrades with breaking changes:** `react-router-dom` 6 to 7 is the only fix for the high npm advisory. Approve the upgrade (with the frontend tests as the safety net), or accept and document the risk? (CC-127)

## Owner answers and decisions (recorded)

| Q | Decision | Status |
|---|---|---|
| Q1 Redis use | Two uses: (1) login sessions (logout / revocation), (2) a **query cache**: embed the query, and on a hit return the stored answer and skip retrieval and the LLM. Cache entries are scoped per user (and per `case_id`) so one user never sees another's cached answer, and they are invalidated when that user uploads or deletes a document. | Decided; match threshold and exact design to be confirmed |
| Q2 Cache policy | Evict least recently used (LRU) when full, plus a TTL. Track hits and misses and expose them. | Decided |
| Q3 Redis optional? | Not answered. Recommendation: Redis is optional; if it is down, the cache is skipped (cache miss) and the app keeps working. | Awaiting owner OK |
| Q4 What is a case | A "case" is a legal matter that groups documents (`case_id`). Recommendation: derive cases from `case_id`, no `cases` table. | Awaiting owner OK |
| Q5 Chunk permissions, tags, source | `permissions` is **private only** (default `private`, the only allowed value, stored and validated so a later multi-user model can extend it); `tags` are free labels; `source` is `upload` or `paste`. Built in ticket C1 (CC-034). | Decided (owner) |
| Q6 Production compose / Caddy | Read as "no": remove the references to `docker-compose.prod.yml`, Caddy and `WORKER_REPLICAS` from `.env.example` and docs. | Decided (confirm) |
| Q7 Chunk size | Keep 800 characters / 120 overlap for now. Hybrid chunking is a later step, after everything else is built, and needs the owner's approval first. Chunk size is not a tuning knob until then. | Decided |
| Q8 Missed target | Record the result and continue. Never stop. Discuss next steps afterwards. | Decided |
| Q9 Gemini model | Change the default to a smaller, cheaper model to avoid rate limits. Pick it from the model list once the key works. | Decided |
| Q10 Auth | Duplicate email: keep `409` with a clear message. Token storage: owner delegated the choice; decided (orchestrator recommendation, owner binding: httpOnly cookie, server validates every request, Bearer header still accepted, `python-jose` to PyJWT). Design: short-lived access JWT (15 min, `ACCESS_TOKEN_EXPIRE_MINUTES`) in an httpOnly `SameSite=Lax` cookie (`Secure` in production); refresh token (7 days, random, only its SHA-256 stored in `refresh_tokens`, rotated on use, revoked on logout) via `POST /api/auth/refresh` and `/logout`; CSRF protection by `SameSite=Lax` plus an `Origin`/`Referer` check against `CORS_ORIGINS` on cookie-authenticated writes; login and register rate limits per email/IP. See README section 10. | Built (Batch A2) |
| Q11 Quota | Build the per-user quota mechanism now, with the default value unlimited. Set real numbers later if API costs need it. | Decided |
| Q12 Eval review | Owner is reviewing about 30 questions in parallel. Work continues meanwhile. | In progress (owner) |
| Q13 Other files | `medical-research-idea.txt` is a separate project. It stays where it is and no agent may read it or take context from it. `planCaseCompass.prompt.md` stays as is. | Decided |
| Q14 react-router upgrade | Not answered. Explanation: `npm audit` flags `react-router-dom` 6.x (open redirect, ReDoS). The fix is the 7.x release, a major upgrade needing small code changes and tests. Recommendation: yes. | Awaiting owner OK |

## Follow-up defects raised by testers

| ID | Severity | Ticket | Defect | Fix idea | Status |
|---|---|---|---|---|---|
| N1 | Medium | CC-022 | A DB row whose `ingest.attempts` has more than 4300 digits makes JSONB decoding raise before the per-document try/except, so the sweeper stops for every other row and that user's document list returns 500 (needs direct DB write access; the API path is closed) | Sweeper selects only ids then loads each row inside the try; cap `attempts`; treat decode errors as a permanent failure of that one document | Fixed on branch ticket/A1b-worker-edge-cases (unit + functional tests on real Postgres); verified by tester A1b (sweeper and worker fail the row alone, live run included); rows the sweeper never touches still break the list, see T-A1b-02 |
| N2 | Low | CC-021 | Heartbeat only fires between embedding batches; one batch slower than `PROCESSING_TIMEOUT_SECONDS` lets the sweeper reset a live worker | Heartbeat from a timer thread, or document the limit | Fixed on branch ticket/A1b-worker-edge-cases (timer thread, unit test); limit: a frozen process cannot beat; verified by tester A1b (beats stop on error, a late beat after a reset does no harm); new gap T-A1b-03 |
| N3 | Low | CC-022 | Failure reason and log line not length-capped when `attempts` is huge | Cap `attempts`, truncate reason | Fixed with N1 (attempts capped at 1,000,000, reason capped at 500 characters); verified by tester A1b |
| N4 | Low | CC-021 | A non-dict top-level `doc_metadata` (DB-only) makes the worker raise `TypeError`; the message is dead-lettered and the sweeper re-publishes forever | Use `{}` when `doc_metadata` is not a dict | Fixed with N1 (worker and sweeper use `{}`; unit + functional tests); verified by tester A1b |
| N5 | Low | CC-022 | README does not state the worst-case recovery delay after kill -9 or a failed release (about 900 + 300 s) or that `INGEST_SWEEP_INTERVAL_SECONDS=0` leaves stuck documents stuck | Document; optionally re-publish skipped messages with a delay | Documented in README (worst-case ~900 + 300 s; interval 0 leaves documents stuck); delayed re-publish not implemented; verified by tester A1b |
| T-A8-1 | Low | CC-127 | CI audits only the `dev` extra, so the `eval` extra is never audited; locally with `--extra eval` the gate fails on `diskcache` 5.6.3 PYSEC-2026-2447 (via `ragas`, no fix yet), which is not triaged | Audit with `--extra eval` too and triage (waive with reason) the diskcache finding | Fixed (A9, branch `ticket/A9-ci-observability`): CI job `dependency-audit-eval`; diskcache waived with reason and expiry; `ci/pip_audit_gate.py --require` and 2 tests |
| T-A8-2 | Low | CC-127 | `ci/pip_audit_gate.py` passed vacuously on any report with no findings, including an empty report or the wrong environment | Gate fails unless `fastapi` and `fastembed` were audited; `test_report_missing_the_app_dependencies_is_flagged` | Fixed (branch `test/A8`) |
| T-A8-3 | Low | CC-100 | `ci.yml` has no `permissions:` block, so `GITHUB_TOKEN` gets the repository default (possibly write); actions are pinned to major tags, not commit SHAs, and service images use floating tags | Add `permissions: contents: read` at the top; optionally pin actions by SHA | Fixed (retest not yet done) in D5 for actions: all 7 third-party actions in `ci.yml` are pinned to the full commit SHA of their major tag, the tag in a comment (SHAs from `git ls-remote https://github.com/<owner>/<action> refs/tags/<tag>`, annotated tags dereferenced; `test_ci_workflow.py::test_every_action_is_pinned_by_full_commit_sha`). Not done: service images (`pgvector/pgvector:pg16`, `redis:7-alpine`, `rabbitmq:3.13-alpine`, `aquasec/trivy:0.58.2`) are still pinned by tag only; the Docker Hub registry API answered HTTP 429 for every digest lookup from this environment, and a digest is never guessed |
| T-A8-4 | Low | CC-102 | `ci/nginx_test.sh` checked all three headers only on `/`; on `/assets/` only `nosniff`, on the unknown path none, though README and CC-102 claimed all three on each | Script checks all three on `/`, `/assets/` and an unknown path, and fails if no asset is found | Fixed (branch `test/A8`, seen in CI) |
| T-A8-5 | Info | CC-101 | CC-101 evidence does not address criterion 5; Trivy runs with `--ignore-unfixed`, so CRITICALs without a fix pass. `.env.example` listed only 5 of the 8 variables compose overrides | State criterion 5 as met for fixable CRITICALs; `.env.example` corrected | Doc fixed (branch `test/A8`) |
| T-A8-6 | Low | CC-100 / CC-101 | A CI run failed once because the backend image build could not download the embedding model from HuggingFace (3 retries, then `Could not load model ... from any source`); a re-run passed. The model download in the Dockerfile has no cache and no fallback | Cache the model layer in CI (build cache) or retry the build step | Fixed, pending retest (branch `ticket/A8b-ci-flakes`: bounded 5-attempt retry loop around both model downloads in `backend/Dockerfile`) |
| T-A8-7 | Medium | CC-100 | Flaky CI: "Docker • compose stack + API smoke" failed once at "Worker is healthy" (run 50610500178); the worker exited 1 with `AMQPConnectionError: Connect call failed` because RabbitMQ's healthcheck (`rabbitmq-diagnostics ping`) went healthy at 10:00:20 but the AMQP listener opened at 10:00:25, and `connect_robust` does not retry a first failed connect; the CI wait loop printed only an empty health log | Healthcheck now `check_port_connectivity`; worker retries the broker connection (`connect_with_retry`, `RABBITMQ_CONNECT_TIMEOUT_SECONDS`), `restart: on-failure:5`; CI wait loop prints state and logs; unit tests added | Fixed, pending retest (branch `ticket/A8b-ci-flakes`) |
| N6 | Info | CC-100 | `ruff check .` reports 6 older issues in `backend/alembic/`; CI lints only `app tests` | Fix or exclude alembic in ruff config | Fixed (retest not yet done) in D5: the 6 findings in `backend/alembic/` were import-order and typing fixes (`ruff --fix`, no behaviour change); `ci/header_echo.py` had 2 N815 findings (`do_GET`, `do_POST`, names required by `BaseHTTPRequestHandler`), now `# noqa: N815`; the CI lint step runs `ruff check app tests eval alembic ../ci` (all passed locally; `fake_llm.py` had no finding). Test: `test_ci_workflow.py::test_lint_step_covers_alembic_and_ci_helpers` |
| T-A9-1 | Medium | CC-104 (criterion 5) | `/ready` reports `rabbitmq: up` while the broker is down: `RabbitMQClient.is_connected` is `connection is not None and not connection.is_closed`, and an aio-pika robust connection stays "open" while it reconnects. Measured (tester A9, real RabbitMQ 3.x, uvicorn 2 workers + worker): `rabbitmqctl stop_app`, polled `/ready` every 3 s for 12 s and again at 35 s: every answer was `{"status":"ready","redis":"up","rabbitmq":"up"} 200`, while the worker log showed `Connect call failed ... Reconnecting after 5 seconds` every 5 s. The new key is wrong exactly when it matters | Track real state: set a flag in the robust connection's `close_callbacks` / `reconnect_callbacks` (or check `connection.transport` is not None / `channel.is_closed`), and test with a fake robust connection that is reconnecting | Fixed (A9 fix commit, retest not yet done): `RabbitMQClient` tracks `_up` with aio-pika's `close_callbacks` / `reconnect_callbacks` and the outcome of publishes; `is_connected` is `_up and not is_closed`. Tests: `test_a9_fixes.py::test_broker_is_down_between_connection_loss_and_reconnect`, `::test_failed_publish_marks_the_broker_down_and_next_success_up` (the first fails with the old logic). Run against a real broker (`rabbitmqctl stop_app` / `start_app`): `is_connected` was `True`, then `False` at 2, 6 and 10 s after the stop, then `True` after the restart |
| T-A9-2 | Low | CC-104 criterion 2 | Log forging in the default `LOG_FORMAT=text`: the access log writes `scope["path"]`, which is percent-decoded, so `GET /zz%0a2026-12-22 10:34:12 INFO  app.access [x] :: POST /api/auth/login 200 1.0ms` produces a second, well-formed log line (verified with `cat -A` on a real uvicorn: `$` after `GET /zz`, then the forged line). Reached through nginx too (`proxy_pass` keeps the encoded URI). JSON format is safe (the newline is escaped). Query strings are dropped, so only the path is affected | Escape control characters in the logged path (`path.encode('unicode_escape')` or log `raw_path`) and in `_TextFormatter` for any message; add a test with `%0a` in the path | Fixed (A9 fix commit, retest not yet done): `escape_control()` (CR, LF, tab, ESC, other control and Unicode line-separator characters become visible escapes) is applied to the method and path in the access log and to every message in the text formatter (tracebacks keep their lines). Tests: `test_a9_fixes.py::test_access_log_path_with_a_newline_is_one_escaped_line`, `::test_text_formatter_never_emits_a_second_line`, `::test_text_formatter_keeps_traceback_lines`, `::test_json_format_keeps_one_line_for_a_forged_message`, `::test_escape_control_characters` |
| T-A9-3 | Low | CC-104 criterion 1 | `new_request_id` uses `re.match(r"^...{1,64}$")`; Python's `$` also matches before a trailing newline, so `new_request_id('abc\n')` returns `'abc\n'` and would be echoed in the header and logged. Not reachable over HTTP/1.1 here (h11 and curl cannot send a newline inside a header value; `abc\r\n` is replaced correctly), so only a defence-in-depth gap | Use `re.fullmatch` (or `\Z`) and add `abc\n` to the parametrized test | Fixed (A9 fix commit, retest not yet done): `_ID_RE.fullmatch`. Tests: `test_a9_fixes.py::test_request_id_with_a_trailing_newline_is_rejected` (5 values incl. `abc\n`), `::test_request_id_ok_values_still_pass` |
| T-A9-4 | Info | CC-104 | (a) The worker's lines carry `request_id: "-"`: the upload request's id is not put in the queue message, so an API log line cannot be tied to the worker line that ingested the document (already disclosed as "no job id"). (b) With `LOG_FORMAT=json` uvicorn's own start-up lines (`INFO: Uvicorn running ...`) stay plain text. (c) `/ready`, `/health` and `/metrics` are not reachable through nginx at all (only `/api/` is proxied; `/ready` returns the SPA page); compose probes the backend port directly. (d) The access log records the document id in the path (`/api/documents/<uuid>`); no user id, email, token, password, question or document text was found anywhere (see `docs/test-evidence/A9-tester/README.md`) | (a) put `request_id` in the message headers and the worker's log context; (b) pass a uvicorn `--log-config` or document it | Noted, not changed. README "Observability" now says the worker's log lines carry `request_id` `-` (the queue message does not carry the upload request's id) and that uvicorn's own start-up lines stay plain text with `LOG_FORMAT=json`; `/ready`, `/health` and `/metrics` are not proxied by nginx (compose probes port 8000 directly) |
| T-A9-5 | Info | tests | `tests/unit/test_b1_fixes.py::test_cosine_alone_is_never_enough_even_when_semantic_matching_is_on` (developer saw one failure) did not fail in 67 isolated runs, including 12 under 40 busy processes on 4 cores, nor in the full 819-test run. The test goes through `QueryCache.begin/store/get_semantic`, which spend a wall-clock budget (`QUERY_CACHE_BUDGET_MS`, default 150 ms): once spent, the cache raises and returns a miss, so `get_semantic(same, ...)` becomes `None` and `.answer` raises `AttributeError`. With `QUERY_CACHE_BUDGET_MS=1` the test fails (`'NoneType' object has no attribute 'over_budget'`, a different assertion path), and the very first fakeredis call in a process took 670 ms wall time (5.8 ms charged to the budget here). Likely cause is that wall-clock budget on a loaded CI box; not proven | Set `monkeypatch.setattr(settings, "query_cache_budget_ms", 10_000)` in the B1 cache unit tests so they do not depend on machine speed | Fixed (A9 fix commit, retest not yet done): `tests/unit/conftest.py` pins `QUERY_CACHE_BUDGET_MS` to 5000 for every unit test (tests about the budget set their own value after it). Test: `test_a9_fixes.py::test_unit_tests_pin_the_cache_budget_high`. The cause was not proven |
| T-D3-1 | Medium | CC-082 (criterion 2) | The drift test is blind to a setting without an alias. `config.py` has `app_name: str = "Case Compass"` (no `Field(alias=...)`), pydantic-settings reads it from `APP_NAME` (verified: `APP_NAME=zz python -c "from app.core.config import Settings; print(Settings().app_name)"` prints `zz`; used as the FastAPI title in `main.py`), and it is in neither `.env.example` nor README section 13. `test_env_example.py` builds its list from `f.alias`, so it stays green (6 passed) when a field with no alias is added to `Settings` (measured: added `zz_noalias: int = 1`, 6 passed; added an aliased field without docs, 3 tests failed as intended). "Every setting in config.py is in .env.example and README section 13" is therefore not guaranteed | Build the set from `field.alias or name.upper()` and add `APP_NAME` to `.env.example` and README 13 (or give it an alias and a row); or add a test that every field has an alias | Fixed (retest not yet done): `app_name` now has `alias="APP_NAME"`; the drift test builds names as `alias or name.upper()`; `APP_NAME` is in `.env.example` and README section 13; the tester's test lost its xfail marker and passes |
| T-D3-2 | Low | CC-077 (criterion 2) | `tests/pages.covered.test.ts` is satisfied by a mention. It tests each page with `new RegExp("pages/<Name>['\"]")` over the raw text of the test files, so a comment containing `pages/Fake'` passes. Measured: added `src/pages/Fake.tsx` alone: 1 failed, 8 passed (correct); then added `tests/zz.test.ts` containing only the comment `// see ../src/pages/Fake'` and an empty `it`: 9 passed. It also reads only `tests/*.test.ts(x)` at top level and only `src/pages/*.tsx`. The page must be imported, not tested, so "at least one test per page" is a weak guard | Match `import ... from '...pages/<Name>'` statements (strip comments first) and require at least one `render(` or `it(` in that file; or use the coverage report and fail a page below a floor (e.g. 50 % in `vite.config.ts` thresholds) | Fixed (retest not yet done): `pages.covered.test.ts` strips comments and matches real `import ... from '...pages/<Name>'` statements (`tests/pageImports.ts`); the tester's `it.fails` case is now a normal `it` in `D3.tester.test.ts` and passes |
| T-D3-3 | Low | CC-053 (criterion 4) | Security headers are doubled on every `/api/` response because the backend (`SecurityHeadersMiddleware`) and nginx both send them. Measured through the repo's nginx config: `curl -i /api/health` shows `X-Content-Type-Options` and `X-Frame-Options` twice, `Referrer-Policy: no-referrer` and `Referrer-Policy: strict-origin-when-cross-origin` (conflicting; the browser applies the last), and two `Content-Security-Policy` headers (backend `default-src 'none'` plus the new nginx policy; browsers enforce both, so the stricter wins and nothing breaks). With `APP_ENV=production` the backend also sends HSTS on every response (`main.py`: `settings.is_production or ...`), so over plain HTTP it is sent regardless of README/nginx's "HSTS only over TLS", and with `X-Forwarded-Proto: https` it would be sent twice. nginx always forwards `X-Forwarded-Proto $scheme` (= `http`), so the backend's own forwarded-proto branch never fires behind this nginx | In `location /api/` add `proxy_hide_header` for the five headers (nginx's set then applies once) or drop the backend ones when behind nginx; add a header-count check to `ci/nginx_test.sh` | Fixed (retest not yet done): `proxy_hide_header` for the five headers in `location /api/`; `ci/nginx_test.sh` asserts one of each on `/api/auth/me` (the stub backend sends all five plus `Cache-Control: no-store`, which still arrives); the tester's test passes |
| T-D3-4 | Info | CC-053 (criterion 4) | HSTS is gated on a client-writable header: nginx reads `$http_x_forwarded_proto` and nginx is the edge in `docker-compose.yml` (published port, no proxy in front), so any client can send `X-Forwarded-Proto: https` and get `Strict-Transport-Security` over plain HTTP (measured on `/`, `/assets/*` and `/api/...`; `HTTPS` upper case works too, `https, http` does not). Impact: none in a browser, because RFC 6797 section 8.1 tells user agents to ignore the header on insecure transport; an attacker cannot make a victim's browser pin anything. The reverse matters more: a TLS terminator that does not set `X-Forwarded-Proto` means the site never sends HSTS, and README does not tell the operator to set it | Document in README section 12 that the TLS-terminating proxy must set `X-Forwarded-Proto` and must overwrite a client-supplied value; optional `set_real_ip_from`-style trust list for the map | Documented (README section 12, "TLS and HSTS behind a proxy"): the TLS proxy must set `X-Forwarded-Proto: https`, a faked header over HTTP has no effect |
| T-D3-5 | Low | CC-053 / CC-102 | `GET /assets` (no slash) answers `301 Location: http://<host>:<port>/assets/` (absolute, built from `$scheme` and the port nginx listens on). Behind a TLS terminator that is a redirect to `http://`, a downgrade for that request (the CSP and the other headers are present on the 301). Only the `/assets` and directory redirects are affected; the SPA has no such links | `absolute_redirect off;` in `server` | Fixed (retest not yet done): `absolute_redirect off;`; `GET /assets` answers `Location: /assets/`; checked in `ci/nginx_test.sh`; the tester's test passes |
| T-D3-6 | Info | CC-077 (criterion 4) | The coverage artifact cannot fail the job: `upload-artifact` has `if-no-files-found: warn`, and `vite.config.ts` has no `coverage.thresholds`, so coverage can drop to any value and CI stays green; `main.tsx` is 0 % but counted. Measured locally: `npm run test:coverage` writes `coverage/{index.html,lcov.info,lcov-report}` (lcov 30 KB), so the artifact is non-empty here; the CI upload itself was not run here | `if-no-files-found: error`; add `coverage.thresholds` (e.g. lines 90) | Fixed (retest not yet done): `if-no-files-found: error`; `coverage.thresholds` lines/statements 92, branches 84, functions 85 |
| T-D3-7 | Info | tests | The developer's note that 10 tests in `test_b1_tester.py` and `test_rate_limit_redis.py` fail locally is an environment problem, not a defect: with the locked environment (`uv sync --frozen --extra dev`, `fakeredis` 2.41.0) both files pass (45 passed) and the whole `-m unit` run is 827 passed, 2 skipped, 17 xfailed, coverage 93.31 % (gate 89). Both files carry `pytest.mark.unit`, so the CI step `uv run pytest -m unit` covers them. The cause of the local failures was not reproduced (the system Python here has no `fakeredis` at all) | Run tests through `uv run` / the lockfile | Closed; README test section now says to run the backend tests through `uv run`. Measured with `uv run`: 830 passed, 2 skipped, 17 xfailed (unit); smoke 9; security 69 passed |
| T-A1b-01 | Low | CC-022 | `public_failure_reason` calls `PUBLIC_REASONS.get(code)` with whatever `ingest.code` holds; a list or object there (DB-only write) raises `TypeError: unhashable type`, so `GET /api/documents` and `GET /api/documents/{id}` return 500 for that user | Use the code only when it is a string, else `error` | Verified by retest A1b (marker removed, test unchanged and passing; list/get with a list or object `code` return the generic sentence on real Postgres) |
| T-A1b-02 | Low | CC-022 / CC-013 | Rows the sweeper never repairs still break the whole document list: an undecodable value in a `ready` or `failed` row, a huge number outside `ingest` (`mark_failed_raw` keeps the other keys), or a non-object `extraction` (DB-only writes) make list, get and delete return 500, so the user cannot even delete the bad row; the Documents page then shows "No documents uploaded yet" (T-A1b-06) | Load the list defensively (skip or redact a row that fails to decode or validate, log its id) and let delete work by id without decoding `doc_metadata` | Verified by retest A1b for values that raise `ValueError`/`TypeError` (huge numbers, non-object `extraction`): list/get fall back to a server-side read, delete works by id, other users' rows stay hidden (404 for get/delete, row untouched), stored SQL-like text is returned as data; browser: `docs/test-evidence/A1b/05-after-retry-list.jpg`. Deep nesting (T-A1b-07) and retry (T-A1b-08) verified by retest A1c |
| T-A1b-03 | Medium | CC-022 | The N2 timer thread beats for as long as `embed_texts` runs, with no upper bound. A hung embedding call in a live process (for example a Hugging Face endpoint request with no timeout) keeps the document `processing` forever: the sweeper never sees it as stuck and the user cannot retry (retry needs `failed`). Before N2 the sweeper recovered it after `PROCESSING_TIMEOUT_SECONDS`. README names only frozen or killed processes as the limit | Stop beating after a maximum job time (for example a few times `PROCESSING_TIMEOUT_SECONDS`) and/or put a timeout on embedding calls; document the limit | Verified by retest A1b (hung embed past the deadline: the sweeper fails it with `timeout` at the attempt cap, the stale worker discards its result, the user's retry succeeds; `PROCESSING_MAX_SECONDS` rejects negative and non-integer values, 0 = 3 x timeout, a huge value just disables the deadline) |
| T-A1b-04 | Low | CC-010 / CC-054 | `POST /api/documents` accepts `NaN`, `Infinity` or `1e400` inside `metadata` (Python's JSON parser allows them); Postgres JSONB rejects them and the API returns 500 instead of 422. Any logged-in user can trigger it; nothing is stored. Older than this branch | Reject non-finite numbers in the request schema (or parse JSON strictly) | Verified by retest A1b (nested `NaN`/`-Infinity`/`1e999` are 422 with `loc` `body.metadata`; the new 422 handler keeps `type`/`loc`/`msg`, drops `input`/`ctx`, so no request value is echoed; the frontend reads `msg`, unchanged) |
| T-A1b-05 | Low | CC-022 | When the database becomes unreachable mid-sweep, the sweeper still opens a session for every remaining id (up to 500). With a host that accepts but never answers, each try waits `DB_CONNECT_TIMEOUT`: measured 18.2 s for 10 documents at 2 s; at the default 15 s a full batch is about 2 hours, and SIGTERM shutdown waits for the sweep | Stop the batch at the first `OperationalError`/`InterfaceError` (as publishing already stops at its first error) | Verified by retest A1b (outage after two rows on real Postgres: the batch stops, rows already reset are still published, the next sweep publishes the rest) |
| T-A1b-06 | Low | CC-071 | The Documents page shows "No documents uploaded yet" when `GET /api/documents` fails (500 or network), hiding the error; seen in the browser while a corrupt row made the list fail (`docs/test-evidence/A1b/01-before-sweep.jpg`). Older than this branch | Show an error message with a retry button when the list query fails | Verified by retest A1b (browser: aborted request and a 500 both show the error with Retry, no empty state; Retry loads the list: `docs/test-evidence/A1b/04-list-error-retry.jpg`, `05-after-retry-list.jpg`). Cosmetic: the header still says "Your Documents (0)" while the list failed |
| T-A1b-07 | Low | CC-022 / CC-013 | A `doc_metadata` nested about 10,000 levels deep (Postgres 16 stores it; DB-only write) makes `json.loads` raise `RecursionError` (Python 3.11 fails from about 1,000 levels), which none of the new handlers catch (they catch `ValueError`/`TypeError`): `GET /api/documents` returns 500 for that user again, delete of the row returns 500, the worker lets the error escape (message dead-lettered) and the sweeper logs and skips the row on every sweep, so it stays `pending` forever. Same class as N1/T-A1b-02 | Catch `RecursionError` with the decode errors (worker claim, sweeper `_sweep_one`, list/get/delete fallback), or bound nesting depth with a `CHECK` | Verified by retest A1c: `RecursionError` is caught with `ValueError`/`TypeError` in the worker claim, the sweeper and the list/get/delete fallbacks. On Python 3.11 (Docker, CI) and 3.13, rows nested 900, 1,000, 1,100 and 10,000 levels deep: list 200, get 200, delete 204; a deep pending row is failed as `corrupt` by the worker and by the sweeper (not re-queued), or ingested where the decoder copes; a deep `extraction` report is dropped, not a 500. Postgres 16 refuses about 20,000 levels (`stack depth limit exceeded`). The earlier strict-xfail tests in `tests/functional/test_a1b_retest_db.py` pass unweakened; new cases in `tests/functional/test_a1c_retest_db.py` |
| T-A1b-08 | Low | CC-022 | `POST /api/documents/{id}/retry` has no fallback: for a `failed` row whose stored data cannot be decoded (exactly the rows the sweeper and worker mark `corrupt`, since `mark_failed_raw` keeps the bad keys) it returns 500. The page shows the Retry button on that row and then "Retry failed: Internal server error" (`docs/test-evidence/A1b/06-retry-corrupt-row-500.jpg`) | Load the status without decoding `doc_metadata` and answer 409 ("re-upload the document") for `corrupt` rows, or hide Retry for code `corrupt` | Verified by retest A1c: retry of the owner's corrupt failed row returns 200 `pending`, metadata `{}`, raw text and old chunks kept, and the real worker (local fastembed model) then ingests it to `ready` with the old chunks replaced; another user's corrupt row 404 and untouched; a corrupt `pending`/`processing`/`ready` row 409 and untouched; a missing id 404. Browser: Retry on a 10,000-level corrupt row turns it `pending`, then `ready` after the worker (`docs/test-evidence/A1c/`). Two side defects: T-A1c-1, T-A1c-2 |
| T-A1c-1 | Low | CC-022 / CC-013 | Retry of a corrupt failed row resets `doc_metadata` to `{}`, so a still-valid PDF `extraction` report (shown in the list through the safe read before the retry) is lost: after the retry the document no longer says which pages were scanned or blank, and a partly scanned PDF looks complete | Keep the decodable keys server-side, e.g. reset to `jsonb_build_object('extraction', doc_metadata->'extraction')` when `jsonb_typeof(doc_metadata->'extraction') = 'object'` (and `page_count` when it is a number) | Open (`test_retry_keeps_a_valid_extraction_report`, strict xfail) |
| T-A1c-2 | Low | CC-022 | `_retry_undecodable` reads the status, then runs `UPDATE ... WHERE id AND user_id` without `status = 'failed'`: two concurrent retries of the same corrupt row both return 200 and both publish a job (forced with a barrier between read and write: `[200, 200]`, 2 messages). A retry that read `failed` before another retry and a worker claim can also reset a `processing` or `ready` row to `pending` with `{}` metadata. The worker skips duplicates, so the cost is wasted work, not data loss. The ORM retry path reads without a row lock, so it has the same race by inspection (not forced) | Add `Document.status == 'failed'` to the `UPDATE` and answer 409 when `rowcount == 0`; for the ORM path load with `with_for_update=True` | Open (`test_double_retry_race_accepts_only_one`, strict xfail) |
| T-A3-1 | High | CC-014 / CC-015 | A hostile PDF freezes the whole API and outlives the time box. A 600 KB PDF with one page whose Flate content stream inflates to 200 MB: PyMuPDF holds the GIL inside single C calls (up to 6.2 s each), so `asyncio.to_thread` does not keep the event loop free. Measured on uvicorn: `/health` took 12.1 s during the upload; with `PDF_EXTRACT_TIMEOUT_SECONDS=2` the `422` came after 12.4 s; with the default 30 s the same file was stored (`201`, 12.5 s). Any logged-in user can repeat it; after a timeout the thread keeps running in the default executor that DB calls now share. A normal 500-page text PDF is fine (11.9 s, `/health` at most 71 ms) | Parse PDFs in a separate process (process pool or `multiprocessing` with kill on timeout), optionally with a memory limit; then the time box is real | Verified by retest A3 (child process `python -m app.services.pdf_worker`, killed at the time box). Real uvicorn, own 610,929-byte PDF inflating to 200 MB: default 30 s box `201` after 9.05 s with `/health` max 9.2 ms (idle max 4.4 ms); 3 s box `422` after 3.04 s, `/health` max 18 ms, child reaped (`returncode` -9), no zombie. Memory bomb (1.5 MB PDF, one 1.5 GB string literal): with `RLIMIT_AS` 1024 MB the child stops at 583 MB RSS and the upload is `422` in 1.9 s; with the cap off (`0`) the same child grew to 13.4 GB and was OOM-killed after 59 s. 10 bombs in parallel with 2 slots: queued, not rejected, no deadlock, all `422` in 3.1 to 15.2 s, `/health` max 22 ms. 200 uploads: API fds 27 before and after, no zombie. API `SIGKILL`ed mid-parse: the orphan child dies on `RLIMIT_CPU` (3.6 s later with a 3 s box). Filename/title cannot reach the child's argv or env (`exec`, fixed arguments; shell metacharacters stored as data). Garbage, crash, non-zero exit: `422`. Python 3.11: unit suite and both bombs pass. Non-root container (`python:3.11-slim`, uid 999, `WORKDIR /app`, 2 workers, 2 GB limit): PDF upload `201`, junk `422`. CI smoke now uploads a PDF (`ci/api_smoke.sh`). New defects T-A3-7 to T-A3-10 |
| T-A3-2 | Medium | CC-014 | The new page-cap line `doc.page_count` (`pdf_extract.py:73`) is outside the try block that turns PyMuPDF errors into `PdfExtractionError`. A 6 KB PDF whose `/Kids` lists one page object 1,000 times (or 200,000 times) makes it raise `RuntimeError: code=7: Invalid number of pages`, so the upload returns `500` instead of `422` | Read `page_count` inside a try and raise `PdfExtractionError` on any error | Verified by retest A3 (both tests pass unchanged; markers removed only) |
| T-A3-3 | Medium | CC-010 / CC-054 | A NUL character (`\u0000`) in `title`, `case_id`, `raw_text`, a `metadata` key or value (`POST /api/documents`) or in `full_name` (`POST /api/auth/register`) returns `500`: Postgres rejects NUL in text and JSONB. The generic handler logs the SQLAlchemy error with its `[parameters: ...]`, so the submitted document text (truncated) ends up in the server log. Older than this branch (same class as T-A1b-04) | Reject NUL in the schemas (`422`) or strip it, as the PDF path already does | Verified by retest A3 on uvicorn + Postgres 16: NUL in `title`, `case_id`, `raw_text`, `metadata` value, key and nested list, upload `title`/`case_id`, search `query`/`case_id`, register `full_name` all `422`; register email `422`; login username/password `401`; NUL in a header or a quoted-octal cookie (`"x\000y"`) `400`/`401`; upload filename NUL stripped (`201`); NUL in password stored fine (bcrypt 5.1 does not truncate at NUL). No `500`, no traceback, the submitted marker text not in the server log |
| T-A3-4 | Low | CC-014 | The per-user quota check and the insert are not atomic (disclosed in CC-014). Measured on uvicorn with `MAX_DOCUMENTS_PER_USER=3`: two parallel PDF uploads at the last slot both `201`, 4 documents stored; two parallel 600-character texts against `MAX_TOTAL_CHARS_PER_USER=1000` both `201`. Quotas are off by default | Lock per user (`SELECT ... FOR UPDATE` on the user row, or an advisory lock) around check and insert | Verified by retest A3 on uvicorn + Postgres 16 (`MAX_DOCUMENTS_PER_USER=2`, one slot left): 2 and 10 parallel JSON creates, and 1+1, 5+5, 10+10 parallel PDF uploads plus JSON creates, each run gives exactly one `201`, the rest `409`, 2 documents stored |
| T-A3-5 | Low | CC-054 | Register stores the email as normalised by `email-validator` (Unicode NFC), login only strips and lower-cases. An email typed in decomposed form (`cafe` + combining accent, as some keyboards produce) registers fine but logging in with the exact same string gives `401`; only the NFC form works | Apply the same normalisation (NFC, or the same validator) to the login username | Verified by retest A3 on uvicorn: an address registered in NFD or NFC is stored NFC, re-registering the other form in capitals is `409`, and login with NFC, NFD, NFD in capitals with spaces, and NFKC all `200` |
| T-A3-6 | Low | CC-014 | The new limit messages reach the user with pydantic's prefix: the Documents page shows "Upload failed: Value error, raw_text is longer than 5000 characters" (`docs/test-evidence/A3/03-raw-text-422.jpg`) | Raise `PydanticCustomError` with a plain message, or strip the prefix in the 422 handler | Verified by retest A3 (browser, `docs/test-evidence/A3-retest/01-limit-message-no-prefix.jpg`: "Upload failed: raw_text is longer than 5000 characters", no "Value error" anywhere in the page; no `raise ValueError` left in `app/schemas` or `app/api`) |
| T-A3-7 | Medium | CC-014 / CC-015 | Waiting for a PDF reader slot is unbounded and requests are not cancelled when the client hangs up, so one user can block every other user's PDF uploads. Measured on uvicorn (`PDF_EXTRACT_TIMEOUT_SECONDS=3`, 2 slots): user A sent 20 hostile uploads and hung up after 0.5 s each (0.7 s of work); user B's normal one-page upload then took 30.1 s. With the default 30 s box the same 20 uploads block uploads for about 300 s per API process, past nginx's default 60 s proxy timeout. `/health` and search are not affected | Bound the wait (answer `503`/`429` with `Retry-After` when no slot frees within a few seconds), limit hostile uploads per user (one PDF parse per user at a time, or an upload rate limit), and stop waiting when the client disconnects | Verified by retest A3 round 2 (real uvicorn, 2 workers, default 30 s box; a 509,211-byte bomb inflating to 200 MB, read in about 12 s). User A sent 20 bombs 0.1 s apart and hung up after 0.5 s each: 13 `429`, 7 hung up; user B's 8 normal uploads `201` in 0.17 to 0.24 s. 100 bombs 0.02 s apart: 92 `429`, 8 hung up; B 0.17 to 0.22 s. Readers of hung-up requests lived at most 0.57 s, at most 2 alive at once, no zombie, none left after; the same through nginx 1.27 with the shipped proxy settings (readers lived at most 0.45 s). 40 hang-ups mixed between waiting and running leak no per-user count (the same user then got 6 of 6 `201`). One account with 6 parallel loops for 26 s never kept others out (victim 37 of 37 `201`, max 0.27 s) but held one slot in each of the 2 processes. `503` came after 1.01 to 1.04 s and `429` at once, both with `Retry-After: 5`; the Documents page shows both messages (`docs/test-evidence/A3-retest2/`). Legitimate load: 4 users uploading a 100-page PDF at once got 3 `201` and 1 `503` (uneven spread over the processes), 6 users 4 `201` and 2 `503`. API worker `SIGKILL`ed mid-parse: the orphan reader finished and exited 12 s later (bounded by `RLIMIT_CPU`). Several accounts together still lock others out: new T-A3-11. Fix as described by the developer: `PDF_EXTRACT_QUEUE_WAIT_SECONDS` default 1: no free slot gives `503` with `Retry-After: 5`; `PDF_EXTRACT_MAX_PER_USER` default 1: a user's second parse in the same API process gives `429` at once; a client that hangs up drops its wait or has its reader killed. Measured on uvicorn, 2 workers, `PDF_EXTRACT_TIMEOUT_SECONDS=3`, user A sending 20 hostile uploads 0.1 s apart and hanging up after 0.5 s: user B's five normal uploads took 0.15 to 0.25 s each (before: 30.1 s); A got `429` for 15 and hung up on 5. Tests: `test_a3_retest.py::test_waiting_for_a_reader_slot_is_bounded` (marker removed) and `test_a3_retest_fixes.py` |
| T-A3-8 | Medium | CC-014 | The PDF reader child inherits the API's whole environment and runs in `backend/`: on uvicorn `/proc/<child>/environ` held `DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `HF_TOKEN`, `RABBITMQ_URL`, `REDIS_URL`; it also imports `app.core.config`, which reads `.env` from its working directory. The child exists to parse hostile files with a C library (MuPDF has had memory-corruption CVEs); it needs none of these, and with them a code-execution bug in the parser reaches every user's data | Start the child with a minimal `env` (`PATH`, `LANG`, `PYTHONPATH` if needed) and pass page/char limits as arguments only, so `pdf_worker` does not import `app.core.config` (or import it without `.env`) | Verified by retest A3 round 2 (uvicorn, 2 workers, parent started with canary `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `HF_TOKEN`, `AWS_SECRET_ACCESS_KEY`, the real `DATABASE_URL`, and `PYTHONPATH`, `PYTHONSTARTUP`, `PYTHONUSERBASE`): `/proc/<pid>/environ` of every live reader sampled during uploads held only `PATH`, `LANG=C.UTF-8`, `PYTHONDONTWRITEBYTECODE`; its cwd was an empty `0700` `/tmp/pdf-reader-*` directory. A `sitecustomize`/`usercustomize`/startup canary on that `PYTHONPATH` ran in the uvicorn processes but in no reader; `worker_command()` run with those variables passed explicitly and cwd set to the canary directory did not run it either (`-I`). The tests lost only their markers (compared with `origin/retest/A3`). Fix as described by the developer: `pdf_isolation.child_environment()` gives the child only `PATH`, `LANG=C.UTF-8`, `PYTHONDONTWRITEBYTECODE`; it runs with `python -I` in an empty temporary directory; `pdf_extract` no longer imports `app.core.config` at module level, so `pdf_worker` does not load settings or `.env`. Tests: `test_reader_child_does_not_get_the_api_secrets` (marker removed), `test_a3_retest_fixes.py::test_worker_module_does_not_load_the_api_settings`, `test_real_worker_command_ignores_dotenv_and_parent_environment` |
| T-A3-9 | Low | CC-014 | The parent reads all child output with `communicate()` and no cap: a child writing 1.5 GB to stdout within the time box raised the API process's peak RSS from 64 MB to 3,068 MB. A healthy child writes at most about `MAX_RAW_TEXT_CHARS` x 12 bytes of JSON plus MuPDF messages (a 790 KB PDF with broken content streams made it print 5.9 MB of `MuPDF error` lines to stdout), so this needs a misbehaving or compromised child | Read stdout in chunks up to a limit (for example 12 x `MAX_RAW_TEXT_CHARS` + 16 MB), then kill the child and answer `422` | Verified by retest A3 round 2 (cap 24,065,536 bytes = 2,000,000 x 12 + 64 KB): a child writing 200 MB got `422` after 0.05 s, 200 MB with no newline 0.14 s, 30 MB trickled over 1.5 s `422` at the cap after 1.16 s; the parent's peak RSS grew by about 25 MB (the cap) per case, not 200 MB; 200 MB on stderr is discarded and the valid result line is read; no child left. Fix as described by the developer: the parent reads stdout in 64 KB chunks up to `MAX_RAW_TEXT_CHARS` x 12 + 64 KB and, above that, kills the child and answers `422`; the child points file descriptors 1 and 2 at the null device before opening the PDF, so MuPDF's messages never reach the parent. Tests: `test_oversized_child_output_is_cut_off` (marker removed; a child writing 200 MB is stopped at the cap in 0.06 s), `test_a3_retest_fixes.py::test_native_noise_on_stdout_and_stderr_never_reaches_the_parent` |
| T-A3-10 | Medium | CC-014 / CC-101 | `PDF_EXTRACT_MEMORY_MB` caps each child, not the total: with the defaults (2 uvicorn workers x 2 children x 1024 MB) the PDF readers may use 4 GB in a backend container whose `mem_limit` is 2 GB (and each API process is about 580 MB). Measured in a non-root `python:3.11-slim` container with `--memory 2g`, 2 workers (without the baked models, so smaller than the real ones): 8 parallel memory-bomb uploads drove 4 children to 420 to 510 MB RSS and the cgroup OOM killer fired (`OOMKilled=true`); it killed a child that time, but it picks the largest process, and a real API worker (about 580 MB) is larger than a capped child, so an API worker and every request on it can be the victim. Not measured with the real image (it could not be built here: the `ghcr.io` uv image is blocked) | Make the reader the first OOM victim (`/proc/self/oom_score_adj` = 1000 in `pdf_worker`) and size the defaults to the container (for example 2 x (580 + 2 x cap) <= `mem_limit`), and document the budget in README section 12 | Verified by retest A3 round 2, with a caveat: `/proc/<pid>/oom_score_adj` of every live reader read `1000`; reader `VmPeak` 101 to 115 MB for a 100-page text PDF (81,918 bytes, `201` in 3.1 s), a 300-page PDF with a 300 x 300 JPEG on every page (7,356,958 bytes, `201` in 1.2 s, 300 pages read, all flagged with unread images) and the 200 MB bomb (`201` in 11.9 s); the 1.5 GB memory bomb peaks at 169 MB (`VmHWM` 121 MB) and is `422` in 0.34 s. The budget test fails, as it should, with `WEB_CONCURRENCY:-3`, `mem_limit: 1g`, `PDF_EXTRACT_MEMORY_MB` 230 or `PDF_EXTRACT_MAX_PARALLEL` 3 (also with `mem_limit: 3g`, because it pins 2048). Not measured in a real 2 GB container (the backend image cannot be built here: the `ghcr.io` uv image is blocked). The formula leaves out uvicorn's supervisor: new T-A3-13. Fix as described by the developer: defaults now `PDF_EXTRACT_MEMORY_MB=220` (200 since T-A3-13), `PDF_EXTRACT_MAX_PARALLEL=2`: budget WEB_CONCURRENCY x (580 + MAX_PARALLEL x MEMORY_MB) = 2 x (580 + 2 x 220) = 2040 MB <= the 2048 MB `mem_limit`; the child also sets its own `oom_score_adj` to 1000, so the kernel picks it before an API worker. Measured: a child's address space peaks at about 103 MB for 300 pages with large images and 123 MB with the API settings imported, so 220 MB leaves about 115 MB of headroom; the 200 MB-inflating hostile file is still read (11.5 s). Not measured in a real 2 GB container: no Docker here. Tests: `test_pdf_reader_is_the_first_process_the_kernel_kills` (marker removed), `test_a3_retest_fixes.py::test_default_pdf_budget_fits_the_backend_container_limit` |
| T-A3-11 | Medium | CC-014 / CC-015 | Two accounts lock every other user out of PDF upload. With the per-user cap of 1 and 2 reader slots per API process, two users who keep a slow PDF in the reader fill a process (the 200 MB bomb is a valid PDF, read in about 12 s and stored; a file that runs into the 30 s time box works as well). Measured on uvicorn, 2 workers, default settings: 2 accounts with 3 loops each for 26 s: a third user's normal upload got `503` 15 of 18 times; 4 accounts with 2 loops: 17 of 17 (12 of 13 in a second run). Accounts are cheap: registration allows 5 per minute per IP and API process, and T-A3-12 removes even that. `/health` and pasted-text uploads are not affected (max 34 ms and 41 ms during the attack) | Charge reader time to the user (for example a per-user budget of reader seconds per window, `429` when spent), or order waiters by recent use / keep a slot for users without a recent parse; consider a per-user PDF upload rate limit | Verified by retest A3d for the reported case, with a large residual (new T-A3-14). Real uvicorn, 2 workers, defaults, Postgres 16, the 610,929-byte hostile file (read in 10.9 s, stored), a victim on its own IP uploading a one-page PDF every 0.5 s, each client bound to its own 127.0.x.y address: 2 accounts x 3 loops on 2 IPs 24 of 28 `201` (before: 3 of 18); 2 accounts x 3 loops on 1 IP 31 of 31; 4 accounts x 2 loops on 1 IP 32 of 32 (the per-IP cap answers `429` at once); 4 accounts on 4 IPs 14 of 23; 6 on 6 IPs 8 of 23; 8 on 8 IPs 0 of 19 (30 s each). With a 377,031-byte file that reads in 7.3 s (under the 8 s express box): 4 IPs 11 of 24, 6 IPs 4 of 21. Account churn (each reader turn with a fresh account, 8 accounts registered per IP): 2 IPs 17 of 36, 3 IPs 3 of 29 in 45 s: T-A3-14. No leak: 40 uploads from 8 accounts on 8 IPs hung up after 0.3 to 6 s (31 hung up, 9 finished): no reader left, no zombie, the same 8 accounts then 8 of 8 `201`, 4 new users at once 4 of 4; at most 4 readers alive during every attack (5 for an instant while a killed reader was reaped). Memory (in process, stand-in reader): 1000 distinct users and IPs leave `_per_user` and `_per_ip` empty and 1000 `_recent` entries (about 1.1 MB traced); 6000 users in 55 s leave 5425 entries: the clean-up starts above 4096 entries and drops only users whose 60 s window has ended, so the table is bounded by the users active in a minute, not by 4096. Least-recently-served order: unit test `test_free_slots_go_to_the_user_served_least_recently` passes; not observed separately on the server. Two corrections to the docs: an account gets up to two express turns per minute, not one (a 0.7 s parse with a 1 s box: `ok`, `ok`, `503`, `503`, charged 1.44 s), because the lane is closed only once the used time reaches the box; and a legitimate PDF that needs more than 8 s is read for 8 s and then refused when the other slot of its process is busy (a dense 500-page text PDF, 576,219 bytes, reads in 8.1 to 9.8 s: 2 users at once 2 `201`; 3 users 1 `201`, 1 `503` after 8.1 s, 1 `503` after 1.1 s; 4 users 2 `201`, 2 `503`). Evidence and scripts: `docs/test-evidence/A3d/`. Developer fix: Developer fix (ticket A3d, `app/services/pdf_isolation.py`, per API process, plain dictionaries): the last `PDF_EXTRACT_RESERVED_SLOTS` (default 1) of the slots is an express lane: a parse there is stopped after `PDF_EXTRACT_EXPRESS_SECONDS` (default 8; answer `503` with `Retry-After`) and only a user with less than that much reader time in the last 60 s may take it, so accounts that keep slow PDFs running cannot hold it; `PDF_EXTRACT_MAX_PER_IP` (default 1) limits parses per client IP across accounts (`429`); free slots go to the waiting user served least recently. Measured on uvicorn, 2 workers, defaults, the 610,929-byte hostile file (about 9.5 s to read), a third user on its own IP uploading a one-page PDF every 0.5 s for 21 s: 2 accounts x 3 loops on different IPs 22 of 25 `201` (before: 3 of 18); 4 accounts x 2 loops on different IPs 8 of 17 `201` (before: 0 of 17); 4 accounts on one IP 29 of 29. Residual risk (README section 5): counters are per API process, and each account on its own IP still gets one express turn per minute; Redis would hold shared counters. Tests: `test_a3_retest2.py::test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader` (marker removed; sets `PDF_EXTRACT_EXPRESS_SECONDS` to 1 as its docstring allows), `test_a3d_proxy_and_pdf_fairness.py` |
| T-A3-12 | Medium | CC-054 / CC-101 | The client IP behind the shipped nginx can be forged. `frontend/nginx.conf` sends `X-Forwarded-For $proxy_add_x_forwarded_for` (the client's own header plus the peer) and the Dockerfile runs uvicorn with `--forwarded-allow-ips='*'`, with which uvicorn 0.52 takes the leftmost entry, the one the client wrote. Measured with nginx 1.27 and the same proxy settings in front of uvicorn: 8 registrations without the header gave 5 `201` then 3 `429`; 8 with a different forged `X-Forwarded-For` each gave 8 `201`. So the per-IP register and login limits can be bypassed (the per-email login limit still holds) and logs record the forged address. README section 10 says only to run uvicorn behind a proxy you control, which the shipped setup does and which is not enough. Older than this branch | Make nginx overwrite the header (`proxy_set_header X-Forwarded-For $remote_addr;`), or give uvicorn the proxy's address or network in `--forwarded-allow-ips` so it takes the rightmost untrusted entry; correct the README sentence | Verified by retest A3d. Real nginx 1.24 with the shipped `server` block (only listen port, root, include paths and the upstream address changed; `proxy_bind 127.0.0.10` stands in for the fixed compose address) in front of uvicorn 0.52, 2 workers, started like the Dockerfile CMD with `FORWARDED_ALLOW_IPS=127.0.0.10`. From a real client at 127.0.0.7, the uvicorn access log showed `127.0.0.7` for all 15 header sets: none, single, three entries, two `X-Forwarded-For` headers, IPv6, `[IPv6]:port`, garbage, `127.0.0.1`, `172.29.250.10`, 600 entries (about 9 KB), `X-Real-IP`, `Forwarded`, `X-Forwarded-Host`/`-Port`, `X-Forwarded-Proto`, `X-Client-IP`/`True-Client-IP`/`CF-Connecting-IP`. Straight to uvicorn from an untrusted address (127.0.0.8, and 127.0.0.1 as the host side of a published port) every forged header was ignored. 8 registrations from one client, each with a different forged `X-Forwarded-For`, `X-Real-IP` and `Forwarded`: 5 `201` then 3 `429` with 1 worker (the same as 8 plain); with 2 workers 6 `201` forged and 5 plain, because each process counts on its own (all 8 logged as the real client); 8 failed logins with different emails: 5 `401` then `429`. Docker: the shipped `nginx.conf` in `nginx:1.27-alpine` at 172.29.250.10 on a `172.29.250.0/24` network, a uvicorn stand-in trusting only that address: through nginx the upstream got `X-Forwarded-For` and `X-Real-IP` replaced by the peer and `X-Forwarded-Proto: http`; a request to the published backend port with a forged header was seen as the gateway 172.29.250.1 with the header ignored, and so was a request from another container (172.29.250.3). `set_real_ip_from` path: with the three lines enabled for an outer proxy that appends (`$proxy_add_x_forwarded_for`), the API saw the real client for all 15 header sets, and a client going around the outer proxy kept its own address. `ci/nginx_test.sh` passes locally against an image with the shipped config and fails (3 checks) with the old `$proxy_add_x_forwarded_for` line; CI run 50644048441 (commit `e69548c`) ran it against `case-compass-frontend:ci` built in the same job (`upstream saw: ... "x-forwarded-for": "172.17.0.1"`), and the compose stack started with the fixed subnet. Caveats (not defects): Docker gives out the lowest free address, so the 9th other container on the network takes .10 and the frontend then cannot start (no `ip_range` in the compose network); `172.29.250.0/24` fails to create if Docker already gave `172.29.0.0/16` to another network (the default pools hand out 172.17 to 172.31); `Forwarded` and `X-Forwarded-Host` pass through nginx unchanged (nothing in the API reads them); the image's default trusts loopback. No CI test checks the client IP that the real backend resolves behind the real compose nginx. Evidence: `docs/test-evidence/A3d/`. Developer fix: Developer fix (ticket A3d): `frontend/nginx.conf` sets `X-Forwarded-For $remote_addr` (replace; commented `set_real_ip_from` lines for a trusted upstream); the backend Dockerfile passes `--forwarded-allow-ips="$FORWARDED_ALLOW_IPS"` with default `127.0.0.1` instead of `'*'`; `docker-compose.yml` gives the frontend container the fixed address 172.29.250.10 (network 172.29.250.0/24) and sets the backend's `FORWARDED_ALLOW_IPS` to it, so the published dev port 8000 is not trusted. Measured with nginx 1.24 and uvicorn 0.54 (register limit 5 per minute): old `nginx.conf` with `'*'`: 8 forged registrations 8 `201`; shipped config with `127.0.0.1` (the peer here is loopback): 5 `201` then 3 `429` with forged headers, the same as without; also 5 and 3 with the new `nginx.conf` and `'*'`. `ci/nginx_test.sh` now sends a forged header through the built image to `ci/header_echo.py` and fails unless a single address equal to `X-Real-IP` arrives. Not run here: the real frontend image in Docker, and the compose network. Tests: `test_a3_retest2.py::test_client_ip_behind_the_shipped_nginx_cannot_be_forged` (marker removed; it now reads the trusted value and the nginx address from the shipped Dockerfile and compose file), `test_a3d_proxy_and_pdf_fairness.py` |
| T-A3-13 | Low | CC-014 / CC-101 | The memory budget (README section 12, the `config.py` comment, `test_default_pdf_budget_fits_the_backend_container_limit`) counts only the API workers and readers: 2 x (580 + 2 x 220) = 2040 MB <= 2048 MB. A uvicorn container with `--workers 2` also runs the supervisor process (28 MB RSS measured) and the multiprocessing resource tracker (16 MB), so the worst case is about 2084 MB, above the `mem_limit`; the stated 8 MB margin is not real. Impact is small because the readers have `oom_score_adj` 1000 and are killed first | Add the supervisor term to the formula and the test (or lower `PDF_EXTRACT_MEMORY_MB`, for example to 200) and state the real margin | Verified by retest A3d. Budget 2 x (580 + 2 x 200) + 44 = 2004 MB <= 2048 MB. The three budget tests fail as they should with `WEB_CONCURRENCY:-3`, `mem_limit: 1g`, `PDF_EXTRACT_MAX_PARALLEL` 3 (3 of 3), `mem_limit: 3g` (2 of 3, it pins the README numbers), `PDF_EXTRACT_MEMORY_MB` 212 or 190 and `API_PROCESS_FOOTPRINT_MB` 603 (README numbers no longer match), `UVICORN_SUPERVISOR_MB` 45 or 0. A value inside the 44 MB margin (`PDF_EXTRACT_MEMORY_MB` 211, budget exactly 2048 MB) passes, and the README check then passes by accident: it looks for the substrings "2048 MB" and "0 MB", which the README already holds. Legitimate PDFs under the 200 MB cap through the real reader: one page 0.14 s, a dense 500-page text PDF (576,219 bytes) 8.1 s with `VmPeak` 108 MB, 300 pages with a JPEG each 0.30 s, 12 pages with 2400 x 2400 JPEGs (5,472,922 bytes) 0.19 s with `VmPeak` 115 MB, the 610,929-byte hostile file 10.9 s (stored); the 1.5 MB memory bomb `422` in 0.31 s (`VmPeak` 168 MB). Not measured in a real 2 GB container. Developer fix: Developer fix (ticket A3d): the budget is `WEB_CONCURRENCY x (580 + MAX_PARALLEL x MEMORY_MB) + 44` (`UVICORN_SUPERVISOR_MB` in `config.py`), and `PDF_EXTRACT_MEMORY_MB` default is now 200: 2 x (580 + 2 x 200) + 44 = 2004 MB <= 2048 MB, 44 MB to spare. With 200 MB the 610,929-byte hostile file is still read (`201` equivalent, 9.5 s) and a 300-page PDF with an image on every page too (0.6 s). Not measured in a real 2 GB container (no image build here). README section 12, `.env.example`, `config.py` updated. Tests: `test_a3_retest2.py::test_memory_budget_counts_every_process_in_the_backend_container` (marker removed), `test_a3d_proxy_and_pdf_fairness.py::test_memory_budget_has_a_real_margin_and_names_the_supervisor` |
| T-A3-14 | Medium | CC-014 / CC-015 | The T-A3-11 fix charges express-lane reader time to the account, and all its counters live in each API process, so fresh accounts or a handful of IPs still lock other users out of PDF upload. Measured on uvicorn, 2 workers, defaults, a victim on its own IP uploading a one-page PDF every 0.5 s: with the hostile file, 8 accounts on 8 IPs (2 loops each): 0 of 19 `201` in 30 s; 6 on 6 IPs 8 of 23; with a fresh account for every reader turn (registration allows 5 per minute per IP and process, 8 accounts per IP used), 3 IPs: 3 of 29 in 45 s. A fresh account always has 0 s used, and an account gets up to two express turns per minute (the lane closes only when the used time reaches `PDF_EXTRACT_EXPRESS_SECONDS`), while README section 5 says one 8 s turn and that such accounts "cannot keep a newcomer out" | Charge the express-lane allowance (and the least-recently-served order) per client IP as well as per account, so new accounts from one address share one allowance; close the lane once used time plus the express box would exceed the allowance; correct README section 5. Many IPs (IPv6 /64s, proxies) still need shared counters (Redis) and a per-IP upload rate | Open. Test: `tests/unit/test_a3d_retest.py::test_fresh_accounts_from_one_address_cannot_keep_the_express_lane_busy` (strict xfail; victim served 0 to 2 of 11 in three runs; with time charged per IP instead of per account it passes, and the other 19 A3d/A3 retest tests still pass) |
| T-B2-1 | Low | CC-074 / CC-121 | `GET /api/cases/%00` (or any id with a NUL byte) returns `500`: the decoded id goes into the SQL `WHERE` and psycopg refuses NUL in text. Any logged-in user can trigger it; nothing is read or written. (`POST /api/documents` with a NUL in `case_id` also gives `500`; older than B2) | Reject ids containing `\x00` with `404` (or `422`) before querying, and in the document schemas | Verified by retest B2 (live uvicorn on Postgres 16): `GET /api/cases/` with `%00`, `a%00b`, `x%00`, `%00%2F..` gives `404` (`%2500`, `%C0%80`, `%u0000` are literal ids, `404`); `case_id` with NUL in JSON create (also as the escaped `\u0000`), the upload form and search gives `422`; the strict-xfail test passes unweakened. Same class in other fields stays open as T-B2-6 |
| T-B2-2 | Low | CC-073 | When `GET /api/documents` and `GET /api/cases` fail, the Dashboard shows the error with Retry but also "No cases yet", "No documents uploaded yet" and counts of `0`, which are not derived from data (same class as T-A1b-06) | Hide the empty states and show a placeholder instead of counts while a query is in error | Verified by retest B2 (vitest and a real Chromium with one route forced to `500`): both lists failing, only `/api/cases` failing (real counts and documents, no "No cases yet") and only `/api/documents` failing (case cards shown, counts and "View all" show `–`, no "No documents"): error with Retry, no empty state. The Cases section is left blank under its heading when only cases fail (the banner explains it) |
| T-B2-3 | Low | CC-074 | `POST /api/documents` (JSON) stores `case_id: ""` as given, while the upload form stores "" as no case. `GET /api/cases` then lists a case with id "" whose Dashboard card links to `/cases/`, which no route matches, so the click returns to the Dashboard | Map an empty (or blank) `case_id` to `None` in `DocumentCreate`, as the upload route does | Verified by retest B2: `""`, space, tab, newline, NBSP, em space, ideographic space, line separator and mixes are stored as no case on JSON create and upload; stored `""` and space-only rows are not listed; another user's blank and real cases stay hidden. Gaps logged as T-B2-7 (stored tab/NBSP rows) and T-B2-8 (zero-width-only ids). The developer changed the test's `Origin` from `http://testserver` to the configured CORS origin: legitimate, because with `http://testserver` the request got `403` from the CSRF check, so the strict xfail was passing on the `403`, not on the defect |
| T-B2-4 | Low | CC-075 | The Settings theme switch is `role="radiogroup"` with two `role="radio"` buttons, but arrow keys do nothing and both buttons are separate Tab stops (WAI-ARIA radio pattern expects arrows and one Tab stop). Usable by keyboard with Tab and Enter; axe does not flag it | Handle ArrowLeft/ArrowRight and use a roving `tabIndex`, or use native radio inputs or `aria-pressed` toggle buttons | Verified by retest B2 in a real Chromium: one Tab stop for the group (the checked radio), ArrowRight/Down and ArrowLeft/Up move choice and focus and wrap, `localStorage` follows, a 2 px focus outline shows on `:focus-visible`, the arrow-chosen theme survives a reload. Home/End do nothing (not needed for two radios). axe-core 4.14.1 on Settings, Dashboard and Case detail, light and dark: 0 violations (`docs/test-evidence/B2-retest/`) |
| T-B2-5 | Info | CC-073 | Case cards say "1 document · 1 chunks" (plural not handled for chunks) | Pluralise "chunk" like "document" | Verified by retest B2 (code and vitest: "1 document · 1 chunk") |
| T-B2-6 | Low | CC-074 / CC-010 | A NUL byte in other text fields still reaches Postgres and gives `500`: `title`, `raw_text` and `metadata` keys or values on `POST /api/documents`, `title` on the upload form, and `query` on `POST /api/search` (psycopg refuses NUL in text and JSONB). Any logged-in user can trigger it; nothing is stored. Older than B2 (same class as T-B2-1) | Reject (`422`) or strip NUL in every request schema string, as `clean_case_id` does for `case_id` | Verified by retest A3 round 2 on uvicorn + Postgres 16: NUL in JSON `title`, `case_id`, `raw_text` (raw and `\u0000`-escaped), a `metadata` key, value, nested list item and nested key, upload `title` and `case_id` (also as raw bytes in a hand-built multipart body), search `query` and `case_id`, register `full_name` and `email`: all `422`; a real NUL byte in the upload filename is stripped (`201`); register `password` `201` (as before); login `401`; `GET /api/cases/a%00b` `404`; document id `%00` `422`; refresh cookie with NUL `401`. No `500`, no traceback, the marker text not in the server log. The strict test passes unweakened (only its marker removed, compared with `origin/retest/B2`). Fix as described by the developer: A3's NUL validation in `DocumentCreate`, `SearchRequest`, the upload form fields and `clean_case_id` through the shared `core/text_safety.py`; `tests/functional/test_b2_retest_db.py::test_nul_in_other_text_fields_is_not_a_500` now passes with its marker removed |
| T-B2-7 | Info | CC-074 | `GET /api/cases` skips stored blank rows with SQL `length(trim(case_id)) > 0`, but Postgres `trim()` strips only spaces, while the write path uses Python `str.strip()`. Rows stored before the fix with a tab, newline or NBSP-only `case_id` are still listed as cases with an invisible title. New writes cannot create such rows | Match the write rule in SQL, e.g. `case_id !~ '^[[:space:]]*$'` plus NBSP, or one-off migration setting blank ids to NULL | Open (`test_stored_unicode_blank_case_ids_are_not_cases`, strict xfail) |
| T-B2-8 | Info | CC-074 | A `case_id` made only of zero-width characters (`\u200b`, `\u200d`, `\ufeff`) is not whitespace for `str.strip()`, so it is stored and listed as a case whose card title is invisible (the card still opens the case) | Also treat ids with no visible character (Unicode category `Cf` only) as blank, or reject them with `422` | Open (`test_invisible_only_case_id_is_no_case`, strict xfail) |
| T-B1-1 | High | CC-061 | The semantic cache serves the answer of a different question. Measured with the app's MiniLM embedder on 40 question pairs that need different answers (`docs/test-evidence/B1-tester/semantic-pairs.json`): at the default 0.95, 9 of 40 (22.5 %) are reused (negation "liable" / "not liable" 0.9959, swapped parties 0.9895, "within" / "after 30 days" 0.9799, "before" / "after the judgment" 0.9698, "accepted" / "rejected" 0.957, "first" / "second appeal" 0.9518); 0.97: 6, 0.98: 4, 0.99: 2 of 40, while 0.99 keeps only 1 of 10 paraphrases, so no threshold separates them. Through the running API all 6 pairs tried returned `semantic-hit` with the first question's answer (`api-isolation-and-semantic.txt`), and the web app shows it under the negated question with nothing to say it was reused (screenshot `06-not-liable-WRONG-semantic-hit.jpg`) | Owner decision needed (the 0.95 design is owner-approved): default `QUERY_CACHE_SEMANTIC_THRESHOLD=1.0` (exact repeats only) until a guard exists; or keep 0.95 but reuse only when both questions have the same negation words, numbers and capitalised names (lexical check on top of the cosine); show "answer reused from a similar question" in the UI with a re-run button | Verified by retest B1 (the default): `QUERY_CACHE_SEMANTIC_THRESHOLD` is 1.0 in `config.py`, `.env.example` and README, compose does not override it, and the running 2-worker API reports 1.0 and answers a reworded question with `miss` (`docs/test-evidence/B1-retest/api_default_threshold.txt`). The guard itself does not hold against new pairs: see T-B1-10. Developer's fix: default `QUERY_CACHE_SEMANTIC_THRESHOLD=1.0` (semantic matching off, exact repeats only); with it on, a wording guard (`services/question_guard.py`: same numbers, negations, capitalised names, content words) must also agree. Measured on the tester's `semantic-pairs.json`: cosine alone 9 of 40 wrong reuses at 0.95 (6 / 4 / 2 at 0.97 / 0.98 / 0.99), with the guard 0 of 40 at every threshold, at the price of reusing 1 of 10 paraphrases at 0.95 instead of 8 (`docs/test-evidence/B1-fix/guard_results.txt`); the guard was written with those pairs in view, so 0 of 40 is a best case. `test_a_question_that_needs_another_answer_is_never_a_semantic_hit` (passes at the default) and `test_even_with_semantic_matching_on_at_0_95_the_wrong_answer_is_not_reused`. The default is a decision awaiting the owner (P12) |
| T-B1-2 | High | CC-061 | A lost version bump serves a deleted document's text while Redis is healthy, wider than the documented "Redis down at the moment of a delete": (a) a 1-second stall (`DEBUG SLEEP 1`) made one call time out and opened the circuit breaker; a `DELETE` in the next 5 s returned `204` without telling Redis, and the next searches were `hit` with the deleted text (`api-lost-bump.txt`, single-worker API); (b) a full Redis with the default `noeviction` policy refuses writes but serves reads: the delete's bump failed with OOM and the deleted text was served as a `hit` (`api-full-memory.txt`). In (b) an upload goes stale too (the upload's and the worker's bumps both fail), contrary to README "an upload or ingestion cannot go stale this way". T-B1-4 widens it further (a bad value opens the breaker) | Keep the per-user documents version in Postgres (`users.docs_version`, changed in the same transaction as the document, read from the user row that `get_current_user` already loads: no extra query, cannot be lost); at least let bumps bypass the breaker and, when one fails, stop serving that user from the cache until a bump succeeds; document that any Redis other than compose's must evict (`allkeys-lru` or `volatile-lru`) | Verified by retest B1: real Postgres + Redis, 24 new functional tests (`tests/functional/test_b1_retest_db.py`): delete, upload, retry and ingestion-finished each with Redis unreachable, with the breaker open, and with a full `noeviction` Redis (12 cases), then Redis back with its old entries: never a hit, never the deleted text; a search already waiting for a slow LLM when the delete commits stores its answer under the old version and the next searches show no deleted text; a delete that commits between the version read and retrieval; FLUSHALL; two users with equal versions never share. On uvicorn `--workers 2` with a 2 s LLM, 6 of 6 rounds of search-in-flight plus delete: no stale answer (`api_race.txt`). Browser: deleted note never shown after the delete (screenshots `05`, `06`). Migration `0006` on 200 000 users and 2 000 documents: upgrade 0.65 s with uv start-up, no table rewrite, all users at 0, NOT NULL default 0, downgrade and upgrade keep every row, one head (`migration_check.txt`). Developer's fix: `users.docs_version` (migration `0006`, bigint, default 0) is bumped by `UPDATE users SET docs_version = docs_version + 1` in the same transaction as upload, delete, retry and ingestion-finished (the worker no longer uses Redis); the search reads it from the user row `get_current_user` loads and puts it in every cache key, so no lost Redis write can matter. `test_a_delete_after_one_redis_timeout_still_invalidates`, `test_a_full_redis_that_refuses_writes_does_not_serve_the_old_answer`, functional `test_a_delete_while_the_breaker_is_open_never_serves_the_deleted_text`, `test_a_full_noeviction_redis_never_serves_a_deleted_or_missing_document` (a real Redis at maxmemory with `noeviction`), `test_upload_ingest_retry_and_delete_each_bump_the_users_version_in_postgres`, `test_migration_0006_adds_the_column_and_roundtrips`. README documents `allkeys-lru` for any non-compose Redis. Moving the version to Postgres is a decision awaiting the owner (P13) |
| T-B1-3 | Low | CC-061 | Semantic entries outlive `QUERY_CACHE_TTL_SECONDS`: every store renews the TTL of the user's whole semantic list, so an entry stays usable as long as the user keeps asking new questions within each TTL. Real Redis, TTL 3 s: an entry 6 s old was served for its own question after its exact key had expired. The documents version still protects against document changes, so this is about the TTL promise, not stale documents | Store the write time in each semantic entry and skip entries older than the TTL (or one key per entry with a sorted index) | Verified by retest B1 (real Redis, TTL 2 s: an entry older than the TTL is not served while newer entries keep the list alive). Developer's fix: each semantic entry stores its write time (`at`) and is ignored once older than `QUERY_CACHE_TTL_SECONDS`; `test_a_semantic_entry_is_not_served_after_its_ttl` passes |
| T-B1-4 | Low | CC-060 / CC-063 | Data errors are treated as outages: a key of the wrong type (`WRONGTYPE` at a cache or limiter key) or a bad version value (`ValueError` raised inside `RedisGate.call`) opens the circuit breaker, so for 5 s the whole process skips Redis: shared rate limits fall back to per-process counting, version bumps are lost (feeds T-B1-2) and "Redis ... is unavailable" is logged. A poisoned version key trips it again on every search of that user. Needs Redis write access | Open the breaker only for connection, timeout and loading errors; treat `ResponseError` and parse errors as a miss for that call (and delete the bad key) | Verified by retest B1 (real Redis: bad JSON, a 1.2 MB value, a list at the exact key, a hash at the semantic key, another user's value: each a miss, breaker stays closed, healed by the next store). Developer's fix: only connection errors, timeouts and a too-slow search open the breaker; any other Redis error is a `RedisDataError` for that call only, and a wrongly typed cache key is deleted (`test_a_poisoned_key_does_not_switch_shared_rate_limits_off`, 3 cases; `test_a_data_error_fails_that_call_only_and_keeps_the_breaker_closed`; functional against a real Redis) |
| T-B1-5 | Info | CC-060 | `cc:{env}:qcm` (hit and miss counters) is the only key written without a TTL (checked with `TTL` on every key after a full run: all cache, version and limiter keys have one). It is a small hash and evictable under `allkeys-lru` | Give it a long TTL or say in README that it is kept on purpose | Verified by retest B1 (real Redis: every key has a TTL > 0, the per-user counters 25 to 30 days; with semantic matching on too). Developer's fix: the counters are now one hash per user (`cc:{env}:qcm:{user_id}`) with a 30 day TTL refreshed on each write; the global `qcm` hash no longer exists (`test_every_key_the_cache_writes_has_a_ttl`; functional `test_every_key_the_cache_and_the_limiters_write_has_a_ttl` on a real Redis) |
| T-B1-6 | Medium | CC-060 / CC-061 / CC-063 | A slow Redis that answers inside `REDIS_TIMEOUT_SECONDS` is never cut off and costs every request many round trips. Measured (proxy adding 100 ms per reply, 8 questions): miss median 1036 ms (122 ms with no Redis), exact hit 517 ms, semantic hit 627 ms, so a hit is slower than no cache. A miss makes about 9 sequential Redis calls (two search limits, version, exact get, semantic list, counter, store, counter, LLM limit), a hit about 5; at 240 ms per reply a search would add about 2 s (estimate, 9 x 240 ms, not measured) | A per-request Redis time budget (skip the rest of the cache work once spent), fewer round trips (one Lua call for both search limits, version and exact get in one pipeline, counters without waiting), or open the breaker on slow replies too | Reopened by retest B1 (partly fixed). Real stack (single uvicorn worker, Postgres, MiniLM and re-ranker, an LLM that answers at once, the tester's delay proxy; `latency_slow_redis.jsonl`, median ms first / second ask): no Redis 116 / 118; +0 ms 113 / 5.2; +30 ms 273 / 101; **+60 ms 424 / 192**; +100 ms 116 / 118 (bypass; one search every 5.8 s re-probes and costs 627 ms); +250 ms 127 / 128. With a 1.5 s LLM: +60 ms miss 1923 against 1619 without Redis, hit 191. So below about 75 ms per reply the budget never trips and a miss pays 5 Redis round trips (`MONITOR`: search-minute, search-day, lookup, the LLM cap, store), a hit 3; README's "a slow Redis ... cannot make searches slower than having no cache" is false between about 30 and 75 ms, and README counts two limiter calls outside the budget where a miss makes three. Breaker: a 0.6 s stall cost one search 376 ms, searches bypassed for 5.06 s, then hits resumed (`breaker_recovery.json`). `test_a_slow_redis_cannot_add_more_than_the_budget_to_a_search` (strict xfail). Developer's fix: one Redis round trip to look up (pipeline) and one to store, counters written after the response, the documents version needs no Redis call, and `QUERY_CACHE_BUDGET_MS` (150) caps the Redis time of one search, after which the breaker opens. Measured in process against a real Redis behind the tester's delay proxy (`docs/test-evidence/B1-fix/slow_redis_results.jsonl`, 120 ms stand-in for the search, median ms miss / hit): no Redis 125 / 125; no delay 127 / 5.0; +30 ms 250 / 98; +100 ms 124 / 124 (breaker opened by the first search; the tester measured 1036 / 517 on the old code); +250 ms 125 / 125. Not fixed: the two shared search rate limits are still two Redis calls and are outside the budget, so with +100 ms and a budget raised to 1000 a hit is 309 ms against 125 without Redis. `tests/unit/test_b1_fixes.py` (round trips counted, slow fake) |
| T-B1-7 | Low | CC-060 | `tests/smoke/test_health.py::test_ready_endpoint` expects `"redis": "disabled"` and fails when `REDIS_URL` is set in the environment (for example a shell prepared for the functional tests or a `.env` with the Compose value); CI passes only because its fast job has no `REDIS_URL` | Set `settings.redis_url = ""` and `redis_gate.reset()` in the test, as `tests/unit/conftest.py` does | Verified by retest B1 (4 smoke tests pass with and without `REDIS_URL`). Developer's fix: the smoke test clears `REDIS_URL` itself (`no_redis` fixture); 4 smoke tests pass with `REDIS_URL` set and unset |
| T-B1-8 | Low | CC-061 / CC-062 | The developer edited the owner-decision table: Q1 status "match threshold and exact design to be confirmed" became "built ... with 0.95", Q1 use (1) "login sessions" is marked superseded, and Q3 "Awaiting owner OK" became "Decided (owner-approved design)". The coordinator reports the cache design as owner-approved, but no owner answer is recorded for dropping Redis sessions (CC-062) or for counting cache hits against the search limit (CC-061 criterion 4). On substance both are defensible: Q10's refresh tokens in Postgres give logout and revocation (an access token stays valid up to 15 minutes after logout, which a Redis session could have closed) | Owner confirms Q1 (1) superseded and the criterion-4 deviation; until then mark them "proposed by the developer" in the table | Verified by retest B1 (rows Q1 and Q3 byte-identical to `main-9v676o`; P11 to P14 present and marked awaiting the owner). Developer's fix: rows Q1 and Q3 of "Owner answers and decisions" are back to the original wording (identical to `main-9v676o`); the developer's changes are proposals P11 (hits count against the search limit), P12 (threshold default 1.0), P13 (version in Postgres) and P14 (no Redis login sessions), marked as awaiting the owner |
| T-B1-9 | Info | CC-061 | `GET /api/system/cache` gives every logged-in user the global hit and miss counters of all users, so one user can watch whether others are searching. No questions, users or cases are exposed | Restrict to an operator role when roles exist, or accept and document | Verified by retest B1 (real Redis: another user sees zeros and an empty `this_process`; no cookie or a bad token: `401`). Developer's fix: `GET /api/system/cache` returns only the caller's own counters (per-user hash); there is no global counter any more (`test_the_cache_endpoint_shows_only_the_callers_own_counters`, unit and functional) |
| T-B1-10 | Medium | CC-061 | The wording guard of the optional semantic matching (`question_guard.py`) drops modal verbs, prepositions, conjunctions, quantifiers, pronouns, wh-words and tense auxiliaries as stop words, and its tokeniser drops `>`, `<`, `≥`, minus signs, currency symbols, `½`, `²` and the letter of a sub-clause such as `12(a)` / `12(i)`. On 54 new different-answer pairs written by the retester (`docs/test-evidence/B1-retest/guard_attack.py`, `guard_attack.txt`, cosines from the app's MiniLM), at 0.95 the cache would reuse **25 of 54 (46 %)** with the guard (34 without it): "must" / "may", "can" / "must", "by" / "to the bank", "to" / "from the tenant", "and" / "or", "some" / "all", "he paid her" / "she paid his", "sued" / "been sued by", `> 5000` / `< 5000`, `-500` / `500`, `12(a)` / `12(i)`; at 0.99 still 5 of 54. Leaving out 4 borderline pairs (shall/should, is/was, will/did, must not/may not): 22 of 50. Genuine paraphrases reused at 0.95: 9 of 25 (36 %). Through the API started with 0.95, 8 of 8 such pairs came back `semantic-hit` with the first question's answer (`api_semantic_guard.txt`). The pairs target the guard's stop-word list on purpose, so 46 % is an attack rate, not a rate for ordinary traffic. Matching is off by default (1.0), so the default is safe. The config comment says the guard allows "at most one extra word"; it allows none | Keep semantic matching off (P12) and say in README and P12 that the guard does not make it safe (the "0 of 40" is the developer's best case); if it is ever wanted, compare the full token sequence including function words and symbols (only articles and punctuation free), or show "answer reused from a similar question" with a re-run button; fix the config comment | Open (`tests/unit/test_b1_retest.py::test_the_guard_refuses_pairs_that_differ_only_in_a_stop_word_or_a_symbol`, 14 strict xfail cases) |
| T-B1-11 | Low | CC-060 / CC-063 | The T-B1-6 fix lets the query cache open the process-wide circuit breaker (`RedisGate.trip`) when one search spends `QUERY_CACHE_BUDGET_MS`. The rate limiters use the same gate, so for `REDIS_COOLDOWN_SECONDS` after every slow search the shared login (per e-mail, per IP), register, search and global LLM limits are counted per process (N times the limit with N processes) although Redis is up and only slow. With Redis at +100 ms per reply, 4 of 145 searches in 20 s reached Redis (`latency_slow_redis.jsonl`), so the shared limits were per process about 85 % of the time (5 s of every 5.8 s); before the fix a slow Redis kept them shared. Needs a Redis that is slow (not down); an attacker cannot cause that from the API | Let the cache skip itself (a cache-only cooldown) instead of tripping the gate the limiters use, or trip only on timeouts | Open (`tests/unit/test_b1_retest.py::test_spending_the_cache_budget_does_not_switch_shared_rate_limits_off`, strict xfail) |
| T-C1-1 | Low | CC-034 | Pasting a comma-separated list (`lease, appeal, roof`) into the tag field and pressing Enter makes ONE tag `lease, appeal, roof`; the comma only splits tags when typed key by key (`TagInput.tsx` handles the `,` key, not the pasted text). The stored tag then never matches a filter for `lease`. Screenshot `docs/test-evidence/C1-tester/10-paste-comma-list-one-tag.jpg` | Split the draft on commas (and newlines) in `commit` / `addTag` | Fixed (pasted text is split on commas and new lines; test in `frontend/tests/C1.tags.test.tsx`; retest not yet done) |
| T-A5-1 | Medium | CC-004 / CC-125 | The login limiter checked the count first and recorded a failure only after the bcrypt verify, so parallel guesses all passed the check before any was counted. Measured: 50 wrong passwords from 10 threads, limit 5: 14 got `401`, the rest `429` (serial guesses were cut off correctly at 5). A brute forcer gets about the thread count in extra guesses per window | Reserve the slot atomically before verifying and give it back on success | Fixed, then reworked by T-A5-3: the slot reservation (`reserve` / `release`) was replaced by a per-account lock around check, verify and record (`app/core/keyed_lock.py`, in process and in Redis); `test_login_parallel_brute_force_does_not_exceed_the_limit` (at most 5 `401` of 50) still passes. Retest not yet done |
| T-A5-2 | Low | CC-014 / CC-123 | The stored `source_filename` kept the client's directory parts and control characters: `../../etc/passwd.pdf`, `/abs/path/x.pdf`, `..\\..\\windows\\evil.pdf` and `<script>alert(1)</script>.pdf` were stored and returned as given. No path is ever opened (checked) and the UI renders text, so impact is low, but CC-123 requires a sanitised stored value | Keep only the base name, drop non-printable characters | Fixed: `clean_filename` in `documents.py`; 4 upload tests red before, green after, plus 10 unit cases |
| T-A5-3 | Low | CC-004 / CC-125 | Side effect of the T-A5-1 fix (tester A5): a login now holds its limiter slots while bcrypt runs, so legitimate logins in flight at the same moment count against the limit. Measured on the real routes with the default limit 5: 8 different users logging in correctly at the same instant from one IP, 3 got `429`; 20 parallel correct logins of one account, 15 got `429`. Behind a reverse proxy all users of one office share an IP, so a burst of six or more simultaneous sign-ins (a class starting) is refused although nobody failed. Before the fix only failures counted. Brute-force protection is unchanged (60 wrong guesses over 2 uvicorn workers: exactly 5 `401`) | Keep the atomic reservation (it is what stops the parallel guess burst) but let the in-flight allowance exceed the failure limit, for example reserve against `limit` plus a small in-flight margin per key and count only confirmed failures against `limit`; or give the IP key a higher limit than the email key | Fixed: `app/core/keyed_lock.py` + `login` in `auth.py`. Attempts for one email run one at a time, only failures count against the email and IP limits, so correct parallel logins are never refused (they wait their turn); other accounts are not delayed. Test: `test_a5_tester.py::test_parallel_correct_logins_from_one_ip_are_not_refused` (strict xfail marker removed, passes), plus `test_a5_fixes_unit.py::test_keyed_lock_*`. Known limit: parallel wrong guesses at DIFFERENT accounts from one IP can pass the IP check together, so the IP limit can overshoot by the number of requests in flight (each account's own limit stays exact). Retest not yet done |
| T-A5-4 | Low | CC-061 / tests | Flaky unit test `tests/unit/test_b1_fixes.py::test_cosine_alone_is_never_enough_even_when_semantic_matching_is_on` (two developers saw one failure). Cause found (tester A5): the test runs the real wall-clock budget `QUERY_CACHE_BUDGET_MS` (150 ms) against fakeredis; if one Redis call (store or the pipeline read) takes longer than 150 ms on a stalled or loaded machine, `_timed` opens the shared circuit breaker (`RedisGate.trip`), `cache.begin(...)` then returns `None` and the test fails with `AttributeError: 'NoneType' object has no attribute ...`. Reproduced deterministically by delaying the fake client by 0.2 s; not reproduced in 60 in-process and 12 cold loaded runs, so the real failure rate is low | In this test (and every cache unit test that does not test the budget) set `monkeypatch.setattr(settings, "query_cache_budget_ms", 60_000)` or inject a fake clock | Fixed (test only): `tests/unit/test_b1_fixes.py::test_cosine_alone_is_never_enough_even_when_semantic_matching_is_on` sets `query_cache_budget_ms` to 60,000 inside the test; the test is a unit test, so the security conftest is not involved. Retest not yet done |
| T-A5-5 | Low | CC-120 / CC-123 | Gaps in the A5 suites found by mutation testing (tester A5). Surviving mutants: (a) removing the user filter from the document query of `GET /api/cases/{case_id}` was not caught, because user B had no documents in the shared case id so the summary check answered `404` first; (b) `test_system_cache_stats_do_not_expose_other_users_data` accepts `200` and only greps for two words, so it cannot fail on a counter leak (the B1 suite does catch that); (c) `test_failed_uploads_store_nothing` asserts `<= 3` after at most 3 stored uploads, which can never fail. 14 other mutants (search `user_id`, `permissions`, `_get_owned`, delete, retry, case list, document list, login reserve and release, `clean_filename`, search rate limit, cache stats) were all caught | Add shared-case-id and per-user cache-counter tests; make (b) and (c) assert real values | Fixed: (c) `test_upload_abuse.py::test_failed_uploads_store_nothing` now asserts the document count is unchanged after refused uploads and +1 after a good one; (b) `test_isolation.py::test_system_cache_stats_do_not_expose_other_users_data` requires `200`; (a) was covered by the tester's tests. Retest not yet done |
| T-A5-6 | Info | CC-126 / CC-123 | Small points (tester A5): (a) the gitleaks allowlist path `graphify-out/cache/stat-index\.json` and regex `sk-abcdef123456` are not anchored, so a real secret in that file name under any folder, or one that starts with `sk-abcdef123456`, would be skipped (checked on a throwaway clone: a real-shaped key planted in `x/graphify-out/cache/stat-index.json` is not reported); (b) the `.env` check in the CI job misses names such as `prod.env`; (c) `gitleaks --no-git` run locally after `pytest` reports the sample keys of `test_secret_hygiene.py` inside the git-ignored `__pycache__/*.pyc` (CI scans a fresh checkout, so it is not affected); (d) `clean_filename` drops Unicode spaces (NBSP, narrow NBSP in macOS names) instead of replacing them with a space, accepts an empty stem (`.pdf`, `..pdf`), and the later cut to 512 characters can remove the `.pdf` end. None of these has a security impact | Anchor the allowlist (`(^|/)graphify-out/cache/stat-index\.json$`, `^sk-abcdef123456$`), widen the `.env` regex, replace Unicode spaces by a space | Fixed: (a) `.gitleaks.toml` path `^graphify-out/cache/stat-index\.json$` and regex `^sk-abcdef123456$` (a key planted at `x/graphify-out/cache/stat-index.json` is reported, checked); (b) CI and `test_secret_hygiene.py::test_env_name_pattern` catch `prod.env`, `.env.local`; (d) `test_a5_fixes_unit.py::test_clean_filename_unicode_spaces_and_empty_stem` and `test_clean_filename_keeps_pdf_ending_when_truncated`; (c) not changed (git-ignored cache, CI unaffected). Retest not yet done |
| L1 | Medium | CC-043 | Default model `gemini-3.8-flash` took 58 s per call and timed out in the app | Default changed to `gemini-3.5-flash-lite` | Fixed |
| L2 | High | CC-042 | Live injection: 2 of 5 payloads followed against the old prompt | Fenced, escaped prompt merged; live re-test: 0 of 10 payloads followed on both lite models | Fixed (live-verified, one sample each) |
| L3 | Low | CC-043 | Answers lacked `[n]` citation markers | Prompt asks for inline citations | Fixed (answers carried `[n]` markers in the live re-test) |
| L4 | Medium | CC-030 / CC-032 | Live: with a 16-document corpus the correct holding chunk (Meera chunk 2, the HELD text) ranks 10th in the fused list and misses the top 5, so "Did the COVID-19 pandemic excuse the whole delay?" is answered "not stated"; the 800/120 chunker also ends chunk 1 with the bare header "HELD" and starts the holding in chunk 2, so one lite model claimed the HELD section is blank. Reranked scores print as 1.0 then 0.0 (sigmoid of strongly negative cross-encoder logits, not min-max; check that the display is still useful) | Not a bug in isolation: it is the known retrieval-quality gap. Candidate fixes: keep a header with the text after it, more overlap, structure-aware or hybrid chunking (needs owner approval, see Proposals), `top_k` above 5, per-document diversity cap, prompt line telling the model not to infer a section is empty when it is cut off | Open. Dev-split experiment (Batch A6, `backend/eval/results/tuning_ledger.md`, 13-document corpus, not the 16-document live case): a per-document cap and a minimum re-rank score make recall worse; a higher final top_k fixes it at a cost (top 8: recall 0.870, hit 0.913, precision 0.141 against 0.761, 0.826, 0.200 at top 5). Needs the owner's decision on the API default `top_k` |
| T-A6-1 | Low | CC-113 | The text of acceptance criterion 2 names the ledger `tuning_log.md`; the code and the ticket evidence use `results/tuning_ledger.md` and `tuning_ledger.json`. The criterion was not updated to the real name. Behaviour is fine (32 rows, ids 1..32 contiguous, all `split: dev`, all per-question ids inside the 50 frozen dev ids, no repeated names) | Change the criterion text to `tuning_ledger.md` | Fixed (retest not yet done) in D5: CC-113 criterion 2 now names `tuning_ledger.md` / `tuning_ledger.json`. Doc only |
| T-A6-2 | Low | CC-113 | The final-run lock is a plain JSON file that anyone can edit. Measured with `eval.guard`: a deleted lock lets a second `--final` run of `v4` through; a lock entry of `{"v4": {}}` is falsy and also lets it through; a corrupt lock crashes with `JSONDecodeError` (fails closed). `--split TEST` and `--variant V4` or `v4 ` are not bypasses (argparse choices and `get_variant` refuse them), and no env var changes the guard. The guard sits in `eval.run.main`; calling `load_questions("test")` directly is not guarded. `final_run.lock.json` is not git-ignored and not yet committed, so deleting it leaves no trace | Test the entry with `variant in lock` instead of truthiness; commit the lock after CC-115 and have a unit test fail if `results/v4.json` exists without a lock entry. State in `guard.py` that the lock stops mistakes, not tampering | Fixed (retest not yet done) in D5. `eval/guard.py` tests presence (`variant in lock`), so `{"v4": {}}` counts as a recorded run; corrupt JSON or a non-object stops with a message saying the lock is corrupt; each entry carries a hash-chain link and `final_run.lock.json.head` holds the last link and entry count, so a deleted lock, an edited or removed entry is refused (`test_eval_guard.py`, 8 new tests). Not done: committing the lock after CC-115 (no final run has happened) and a test that `results/v4.json` implies a lock entry (older `results/v*.json` pre-date the guard). Tamper-evident only: someone who rewrites both files consistently can reset it, and `load_questions("test")` called directly is still unguarded. The D2 CI hash of the lock before and after the smoke run is unaffected (the smoke never writes it) |
| T-A6-3 | Low | CC-114 | Criterion 1 says only existing parameters, no new pipeline stage. `tune.py` also tries `per_doc_cap` and `min_score` (no such settings exist in the app; implemented as post-filters inside the tuner) and `top_k`. All were rejected or left as proposals and nothing is applied, so no shipped behaviour changes, but the L4 experiment rows go beyond the criterion as written | Either amend criterion 1 to allow the L4 experiments or mark those rows as out-of-scope exploration | Fixed (retest not yet done) in D5: CC-114 criterion 1 now states which extra knobs the tuner tried (`top_k`, per-document cap, minimum re-rank score) and that none were applied |
| T-A6-4 | Low | CC-114 | `tune.py` docstring and ledger header say the test split "is never loaded". `load_questions("dev")` still reads every `questions/*.jsonl` line, parses the test questions into objects and then drops them; the assertion `q.split == "dev"` only checks the result. No test question or answer reaches scoring or the ledger (verified: all ledger question ids are dev ids), but the claim is stronger than the code. Also a trial name differing only in case (`Baseline`) is accepted as new | Reword to "never scored or logged", or filter by the manifest before parsing; compare names case-insensitively | Fixed (retest not yet done) in D5: `load_questions` decides the split from the question id on the raw line and skips other-split lines before JSON decoding or building a `Question`; docstring and ledger header reworded ("no test-split question is parsed, scored or logged"). Test: `test_eval_dataset.py::test_loading_dev_never_constructs_or_decodes_a_test_question`. The case-insensitive trial-name comparison was not changed |


| T-D2-1 | Medium | CC-104 criterion 3 | A busy or invalid worker metrics port kills the worker. `main()` calls `start_metrics_server(host, port)` with no error handling before the consumer starts. Measured: binding the same port twice raises `OSError` (address in use); host `not-a-host.invalid` raises `socket.gaierror`. With compose's fixed `WORKER_METRICS_PORT=9101` (e.g. a second worker replica on the host network, or any process already on 9101) the ingest worker exits at start-up and no document is ever ingested, because of an optional diagnostics feature | Wrap the start in `try/except OSError` (gaierror is an `OSError`), log a warning and run without metrics | Fixed (retest not yet done) in D2. Test: `tests/unit/test_d2_tester.py::test_busy_metrics_port_does_not_stop_the_worker` (now a normal test) |
| T-D2-2 | Medium | CC-100 / CC-111 | Latent: the `eval-smoke` step "The held-out test split was not touched" runs `test ! -e eval/results/final_run.lock.json`. The lock is not git-ignored and T-A6-2 / CC-115 plan to commit it after the one final run; from then on a fresh checkout contains the lock and this step fails on every push, so the whole job (and the CI gate) goes red for a correct state. The check also cannot prove "not touched": the smoke passes `--split dev`, which `guard.py` already enforces | Replace with a before/after comparison (hash `final_run.lock.json` if present before the run and compare after) or drop the file check and keep `git diff --exit-code -- eval/results` plus a check that no `--final` appears in the job (already unit-tested) | Fixed (retest not yet done) in D2. Test: `tests/unit/test_d2_tester.py::test_eval_smoke_does_not_forbid_a_committed_final_lock` (now a normal test) |
| T-D2-3 | Low | CC-111 | `ci/eval_smoke_check.py` only range-checks scores (`0 <= x <= 1`). A result file with `hit@5 = 0`, `recall = 0` and empty `retrieved` lists for all 9 questions passes (`check()` returns no errors), so a retriever that returns nothing (broken SQL, empty embeddings, wrong table) would keep the smoke green; it only proves the CLI runs. Measured against the locally run files V0 hit@5 1.00 and V3 hit@5 1.00 | Require `hit@5 >= 0.5` (the dev smoke is 1.00 for both variants) and at least one retrieved chunk for every answerable question | Fixed (retest not yet done) in D2. Test: `tests/unit/test_d2_tester.py::test_eval_smoke_check_rejects_a_retriever_that_finds_nothing` (now a normal test) |
| T-D2-4 | Low | CC-104 | The worker metrics `ThreadingHTTPServer` handler sets no socket timeout (`BaseHTTPRequestHandler.timeout` is `None`). Measured: 300 connections that sent `GET /metr` and then idled each hold a thread (`threading.active_count()` 301) until the client closes; the server still answered a normal scrape, and a 100 KB request line was refused with 414. Reachable only from the compose network (port not published), and a thread per idle socket is cheap, so this is resource hygiene rather than a way to stop the worker | Set `_Handler.timeout = 10` | Fixed (retest not yet done) in D2. Test: `tests/unit/test_d2_tester.py::test_worker_metrics_handler_has_a_socket_timeout` (now a normal test) |
| T-D2-5 | Low | CC-104 criterion 4 | The job id is a `ContextVar`; `threading.Thread` does not copy context, so the `ingest-heartbeat` thread's lines ("Document ... exceeded the processing deadline", "Could not refresh heartbeat") have no `job=` / `job_id` although they belong to a job. The README discloses this ("Lines from the heartbeat timer thread and the sweeper are outside a job"), but the message does contain the document id and the docstring of `process_document` says "every log line of this job". Measured: with `job_id_var` set to `job-xyz`, the deadline line is logged from the thread with `job_id_var.get()` equal to `None` | Start the thread with `contextvars.copy_context().run` (or set `job_id_var` inside `_run`) | Fixed (retest not yet done) in D2. Test: `tests/unit/test_d2_tester.py::test_heartbeat_thread_log_lines_carry_the_job_id` (now a normal test) |
| T-D2-6 | Info | CC-104 criterion 3 | (a) The API's `/metrics` also renders the worker series (`casecompass_ingest_failures_total 0`, empty ingest histogram) and the worker's `/metrics` renders the API series at zero; a dashboard that reads the API endpoint would show "0 ingest failures" while the worker has failed documents. The README states the processes are separate, so this is a labelling risk only. (b) `casecompass_ingest_jobs_total{outcome="failed"}` is also counted when an unexpected exception escapes `process_document` (nothing marked the document failed), so `casecompass_ingest_failures_total` ("jobs that ended with a failed document") can slightly over-count. (c) Not verified: a real `docker compose up` (no Docker daemon here), so the 9101 binding and the unpublished port were checked only in the YAML | (a) Render only the series a process owns, or add a `process` label from a closed set; (b) set the outcome from the return value only | Noted; counting unchanged, README now says a family from the other process shows 0 |
| T-D5-1 | Medium | CC-113 (T-A6-2) | The claim "legacy locks honoured while no `.head` exists" holds for exactly one run. Measured with `eval.guard`: a legacy lock `{"v4": {split, at}}` accepts `write_lock("test", "v0")`, which writes a chained `v0` entry and creates `.head`; from then on `_verify_chain` finds the `v4` entry has no `chain` and `check_split_allowed(..., "v1")` raises "entry 'v4' was edited or the lock was tampered with" for every variant, so the guard bricks itself after the first post-upgrade final run | Treat entries without `chain` as a legacy prefix: on the first `write_lock`, re-chain them (or start the chain at the last legacy entry) and verify only chained entries; test the sequence legacy, write v0, check v1 | Fixed (retest not yet done) in D5-fix: entries without a chain are re-chained, from their own recorded fields, on the first `write_lock` (`test_legacy_lock_still_works_after_one_chained_run`, `test_legacy_entries_are_rechained_on_first_write`) |
| T-D5-2 | Medium | CC-113 (T-A6-2) | Deleting only `final_run.lock.json.head` is not detected: with no `.head` the guard falls back to legacy mode and skips the chain check. Measured: `write_lock("test","v4")`, delete `.head`, replace the lock by `{}`, `check_split_allowed("test", True, "v4")` passes (also: delete `.head`, then ask for `v0`, passes). Two file edits (one deletion) defeat the "deleted or edited entry is refused" claim; the README says only "both files edited consistently" resets it | If any lock entry carries a `chain` and `.head` is missing, refuse (a chained lock without its head was tampered with); an empty or absent lock stays legal | Fixed (retest not yet done) in D5-fix: a lock with chained entries and no `.head` is refused, and so is an emptied lock with no `.head` once a `.flock` marker says a run was recorded. Still undetected: deleting `.head`, the marker and the entries together (the file is committed after CC-115 so git shows it) |
| T-D5-3 | Low | CC-113, CC-115 | The check runs before the (long) run and `write_lock` after it, with no lock between. Measured: two threads each did `check_split_allowed` then `write_lock` for `v4`: both passed the check, both wrote; `write_lock` overwrites `data[variant]` without refusing a variant that is already recorded, so the second run replaces the first entry (the chain stays valid). A run that crashes after writing `results/v4.json` and before `write_lock` is never recorded either | In `write_lock` refuse (`SplitGuardError`) when the variant is already in the lock; take an exclusive file lock (`fcntl.flock`/`O_EXCL` marker) from the check until the entry is written, or write the lock entry before the run and mark it done after | Fixed (retest not yet done) in D5-fix: `write_lock` takes an exclusive `flock` on `<lock>.flock` and refuses an already recorded variant (8-thread test records exactly one). A crash after the results are written and before `write_lock` still leaves no record; documented in the docstring |
| T-D5-4 | Low | CC-113 | `write_lock` writes the lock file and then `.head`, non-atomically. If the second write fails (head is unwritable, disk full, process killed), the lock has the new entry and `.head` the old one; every later check, for every variant, fails with "an entry was removed or added" until a human repairs the files. Measured by making the head write raise `OSError`. It fails closed, but the message blames tampering and the one real recorded run is then unprovable | Write both to temp files and `os.replace` the head last (or write the head first with the pending entry); say "interrupted write" in the message when `count` is exactly one behind | Fixed (retest not yet done) in D5-fix: lock and `.head` are each written to a temp file and `os.replace`d, lock first; a head exactly one entry behind a valid chain is treated as an interrupted write and accepted, and the next `write_lock` repairs it (`test_failed_head_write_does_not_leave_the_lock_inconsistent`) |
| T-D5-5 | Low | CC-114 (T-A6-4) | `load_questions` filters on the first raw `"qid"` match (`_QID_RE`, no JSON unescaping) but builds the `Question` from the JSON-decoded last key. Measured with a temp dataset: (a) a line with two `qid` keys (`dev` id first, `test` id second) is returned by `load_questions("dev")` with `q.split == "test"`; (b) a JSON-escaped qid (`"\u00e9..."`) is hashed in escaped form, so a dev question is dropped from `dev` and returned by `load_questions("test")` with `q.split == "dev"`; (c) a key written `"\u0071id"` makes the regex miss and the fallback `json.loads` decodes the whole line, contradicting "never decoded". The 150 real lines all agree (checked), so no shipped data is affected; the pre-filter is not a hard guarantee | Anchor the pattern to the start of the line, accept only `[A-Za-z0-9_.-]+`, raise on a non-match (no fallback decode) and on a duplicate key (`object_pairs_hook`), and assert `q.split == split` before appending | Fixed (retest not yet done) in D5-fix: the id is taken with an anchored key pattern and JSON-unescaped before hashing; no `qid` key (also one spelled with escapes) or more than one raises `ValueError`; after decoding the id and split are asserted and a mismatch raises |
| T-D5-6 | Low | CC-091 | The `USER_PATH` scan is case-sensitive and covers only `C:\Users\` and `/Users/<name>/`. Measured misses: `C:/users/bob`, `c:\USERS\bob`, `/home/bob/...`, `/Users/bob` (no trailing slash). Tracked files already hold such paths: `docs/pdf-source/overview.html` has `file:///home/user/CaseCompass/docs/screenshots/...` image sources and `docs/pdf-source/README.md` repeats the example (no username of the owner, but the pattern the ticket wants gone). The criterion "no absolute user paths" is met only for the Windows-profile form | Make the pattern case-insensitive, add `/home/<name>/` (allow `/home/app/` in the Dockerfile), and make the PDF sources use relative image paths or document the build root | Fixed (retest not yet done) in D5-fix: the pattern is case-insensitive for `C:\Users`, also flags `/Users/<name>` (no trailing slash) and `/home/<name>/` (`/home/app/` allowed); the `file:///home/user/CaseCompass/...` image paths in `docs/pdf-source/overview.html` and the note in `docs/pdf-source/README.md` are now relative (`../screenshots/...`); `docs/test-evidence/` (captured logs) is skipped. The overview PDF was not regenerated: only the image source attribute changed, not the rendered content |
