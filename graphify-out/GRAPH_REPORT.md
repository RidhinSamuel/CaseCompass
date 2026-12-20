# Graph Report - agent-ac16d4ef2ff5d1efb  (2026-12-20)

## Corpus Check
- 170 files · ~146,806 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 27 file(s) not represented in the graph (top: .jsonl 13, (none) 8, .conf 2)

## Summary
- 2100 nodes · 4176 edges · 140 communities (105 shown, 35 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 221 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `d68a67e6`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- sqlalchemy
- rag.py
- Project Overview PDF Concepts
- run.py
- create_access_token
- pytest
- Register.tsx
- test_health.py
- Sliding-Window Rate Limiter
- login
- test_a3_tester.py
- Upload Route Tests
- Dashboard Screenshot
- test_upload_route.py
- Documents Page Screenshot
- test_ingest_worker.py
- Welcome Hero Panel
- Documents.tsx
- Upload Case File Form
- User Isolation Screenshot
- RabbitMQClient
- Answer generation (rag.py, Gemini via OpenAI SDK)
- Search Answer Screenshot
- CI Step Definitions
- AI Judicial Research Assistant
- Documentation must match the code
- depends_on
- AI Search Page (AI Judicial Research Assistant)
- Compose Backend Env Vars
- steps
- auth.py
- Eval README
- Hybrid retrieval (hybrid_search.py)
- environment
- Compose Build Config
- ci.yml
- CI Functional Job
- Tickets
- context
- Compose Volumes & Redis
- authSlice.ts
- environment
- services
- postgres
- Plan: Case Compass RAG Judicial AI Platform
- sweep_once
- Compose Backend Service
- Compose RabbitMQ Service
- Compose Healthchecks
- Login Screenshot
- Register Screenshot
- CI Frontend Job
- backend-fast
- backend-functional
- CI Env Vars
- Favicon Branding
- json
- render.js
- Vite Env Types
- API Package
- Core Package
- test_rabbitmq.py
- test_sweep_stops_the_batch_when_the_database_is_unreachable
- jobs
- ingest_worker.py
- case-compass-backend
- test_ingest_worker_db.py
- test_auth_routes.py
- test_requeue.py
- test_jwt.py
- test_a1b_tester.py
- helpers.tsx
- uuid
- test_hardening.py
- schemas/document.py
- Rules
- test_a1c_retest_db.py
- _HeartbeatTimer
- SlidingWindowLimiter
- FakeDB
- build_messages
- Rules
- documents.py
- embeddings.py
- chunk_text
- security.py
- FakeIterator
- Case Compass requirements and tickets
- report.py
- auth_tokens.py
- test_undecodable_rows.py
- requeue.py
- e2e/package.json
- rabbitmq.py
- Okapi BM25 in SQL
- 0001_initial.py
- with
- FakeExchange
- test_pip_audit_gate.py
- legacy.py
- .connect_with_retry
- schemas/user.py
- retry_delay_seconds
- fake_llm.py
- browser-1/README.md
- cloud-setup.sh
- {
  useRegisterUserMutation,
  useLoginUserMutation,
  useLogoutUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}
- frontend
- _FakeDB
- test_a3_tester_db.py
- security_headers
- worker
- DocumentCreate
- answer_question
- steps
- LLMUnavailableError
- health
- test_garbage_ingest_metadata_neither_breaks_worker_nor_sweeper
- make_doc
- _insert_raw_meta
- FakeClient
- test_undecodable_attempts_row_is_failed_alone_by_the_sweeper
- _FakeConn
- api
- A3/README.md

## God Nodes (most connected - your core abstractions)
1. `Tickets` - 73 edges
2. `sweep_once()` - 35 edges
3. `create_access_token()` - 33 edges
4. `Store` - 28 edges
5. `_doc()` - 25 edges
6. `process_document()` - 24 edges
7. `Settings` - 23 edges
8. `Document` - 23 edges
9. `get_current_user()` - 22 edges
10. `User` - 21 edges

## Surprising Connections (you probably didn't know these)
- `CC-022 Re-queue stuck documents` --references--> `_queue()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `CC-013 List, get, delete, retry documents with owner isolation` --references--> `_get_owned()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `Verification runs (2026-12-20, this worktree)` --references--> `test_register_login_me()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_auth_flow.py
- `CC-016 Make the functional suite repeatable` --references--> `test_register_login_me()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_auth_flow.py
- `Okapi BM25 in SQL` --semantically_similar_to--> `Okapi BM25 in SQL`  [INFERRED] [semantically similar]
  docs/pdf-source/overview.html → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Evaluation variants V0-V5** — backend_eval_readme_v0, backend_eval_readme_v1, backend_eval_readme_v2, backend_eval_readme_v3, backend_eval_readme_v4, backend_eval_readme_v5 [EXTRACTED 1.00]
- **Hybrid retrieval pipeline stages** — readme_dense_search, readme_bm25, readme_rrf, readme_cross_encoder [EXTRACTED 1.00]
- **Async ingestion path** — readme_pdf_extract, readme_rabbitmq, readme_ingest_worker, readme_chunker, readme_embeddings [EXTRACTED 1.00]
- **Document Ingestion Pipeline (upload -> queue -> chunk/embed -> ready)** — docs_screenshots_04_dashboard_upload_case_file_button, docs_screenshots_04_dashboard_ingestion_queue_card, docs_screenshots_04_dashboard_asynchronous_vector_chunking, docs_screenshots_04_dashboard_embedded_chunks_card, docs_screenshots_04_dashboard_document_status_ready [INFERRED 0.75]
- **Async Document Ingestion Flow** — docs_screenshots_03_documents_queue_ingestion_job_button, docs_screenshots_03_documents_rabbitmq_ingestion_worker, docs_screenshots_03_documents_chunking_and_embedding, docs_screenshots_03_documents_document_status_badge [INFERRED 0.85]
- **RAG Search Flow: query -> hybrid retrieval -> chunks -> cited answer** — docs_screenshots_05_search_answer_search_query_form, docs_screenshots_05_search_answer_hybrid_vector_keyword_search, docs_screenshots_05_search_answer_retrieved_context_chunks, docs_screenshots_05_search_answer_synthesized_rag_answer [INFERRED 0.85]
- **Query -> Hybrid Retrieval -> Cited RAG Answer flow** — docs_screenshots_06_search_citations_search_query_form, docs_screenshots_06_search_citations_hybrid_vector_keyword_search, docs_screenshots_06_search_citations_retrieved_context_chunks, docs_screenshots_06_search_citations_synthesized_rag_answer, docs_screenshots_06_search_citations_inline_citations [INFERRED 0.85]
- **Tenant isolation demo: second user query yields zero chunks and refusal answer** — docs_screenshots_07_isolation_second_user, docs_screenshots_07_isolation_covid_delay_query, docs_screenshots_07_isolation_retrieved_context_chunks, docs_screenshots_07_isolation_empty_answer [INFERRED 0.85]
- **Partial scan disclosure flow: detect missing text layer, warn on upload, show pages read on document card** — docs_screenshots_08_partial_scan_warning_text_layer_detection, docs_screenshots_08_partial_scan_warning_scanned_pages_warning, docs_screenshots_08_partial_scan_warning_document_card_pages_read, docs_screenshots_08_partial_scan_warning_ocr_recommendation [INFERRED 0.85]

## Communities (140 total, 35 thin omitted)

### Community 0 - "sqlalchemy"
Cohesion: 0.16
Nodes (5): Base, TimestampMixin, DocumentChunk, Document, main()

### Community 1 - "rag.py"
Cohesion: 0.17
Nodes (13): _generate(), _get_client(), _retry_after(), _reply(), _status_error(), test_bad_request_maps_to_502(), test_client_uses_configured_timeout_and_retries(), test_missing_api_key_is_reported_not_crashed() (+5 more)

### Community 2 - "Project Overview PDF Concepts"
Cohesion: 0.06
Nodes (34): _enforce_search_limits(), _retry_headers(), rrf(), apply_rerank(), fuse(), hybrid_search(), retrieve_candidates(), RetrievedChunk (+26 more)

### Community 3 - "run.py"
Cohesion: 0.16
Nodes (12): attach_references(), chunk_spans(), database_url(), load_corpus(), load_questions(), norm(), Question, split_of() (+4 more)

### Community 4 - "create_access_token"
Cohesion: 0.19
Nodes (15): create_access_token(), decode_access_token(), test_bearer_header_still_works_without_origin(), test_bearer_write_ignores_csrf(), test_cookie_alone_authenticates_a_read(), test_inactive_user_is_rejected(), test_default_access_token_lifetime_is_15_minutes(), test_each_token_has_a_unique_jti() (+7 more)

### Community 5 - "pytest"
Cohesion: 0.05
Nodes (39): get_settings(), Settings, _normalise(), verify_csrf(), api(), _post(), test_deadline_shorter_than_the_beat_interval_sends_no_beat(), test_deeply_nested_metadata_is_rejected_not_500() (+31 more)

### Community 6 - "Register.tsx"
Cohesion: 0.20
Nodes (7): useAppDispatch(), Login(), handleSubmit(), Register(), handleSubmit(), Search(), errorDetail()

### Community 7 - "test_health.py"
Cohesion: 0.31
Nodes (6): _DownEngine, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint(), test_ready_returns_503_when_db_down()

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.08
Nodes (35): devDependencies, eslint@^10.17.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1, globals@^17.15.0, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @types/node@^20.11.0 (+27 more)

### Community 9 - "login"
Cohesion: 0.14
Nodes (10): _clear_auth_cookies(), _client_ip(), login(), logout(), me(), refresh(), register(), _set_auth_cookies() (+2 more)

### Community 10 - "test_a3_tester.py"
Cohesion: 0.05
Nodes (30): extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, test_login_with_the_exact_nfd_string_used_to_register(), test_nul_in_create_fields_is_not_500(), test_nul_in_full_name_is_not_500(), test_parallel_uploads_at_last_slot_store_only_one() (+22 more)

### Community 11 - "Upload Route Tests"
Cohesion: 0.12
Nodes (13): _doc(), FakeDb, _real_doc(), setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_failed_document_returns_short_fixed_reason_not_internals() (+5 more)

### Community 12 - "Dashboard Screenshot"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 13 - "test_upload_route.py"
Cohesion: 0.14
Nodes (12): FakeDb, _pdf(), test_create_document_drops_client_supplied_ingest_key(), test_save_and_queue_strips_ingest_key_for_every_caller(), test_upload_blank_pdf(), test_upload_non_pdf_content(), test_upload_partly_scanned_pdf_reports_skipped_pages(), test_upload_too_large() (+4 more)

### Community 14 - "Documents Page Screenshot"
Cohesion: 0.12
Nodes (23): dependencies, lucide-react@^1.94.0, react@^19.3.1, react-dom@^19.3.1, react-redux@^9.1.0, react-router-dom@^7.18.8, @reduxjs/toolkit@^2.2.0, apiSlice (+15 more)

### Community 15 - "test_ingest_worker.py"
Cohesion: 0.06
Nodes (39): TransientError, handle_message(), InvalidMessageError, _doc(), env(), run(), FakeSession, Store (+31 more)

### Community 16 - "Welcome Hero Panel"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 18 - "Documents.tsx"
Cohesion: 0.18
Nodes (9): ExtractionReport, Documents(), handleDelete(), handleRetry(), handleUpload(), formatSize(), POLL_INTERVAL_MS, describeSkippedPages() (+1 more)

### Community 19 - "Upload Case File Form"
Cohesion: 0.18
Nodes (15): AI Search, Case ID Tag, Document Chunking and Embedding, Delete Document Action, Document Card (Meera Raghavan v. Coastline Builders), Document Ingestion Status Badge (READY), Documents Page Screenshot, Queue Ingestion Job Button (+7 more)

### Community 20 - "User Isolation Screenshot"
Cohesion: 0.21
Nodes (13): AI Search Page Screenshot (AI Judicial Research Assistant), Filter Case ID Dropdown, Force Majeure Clause (COVID-19 delay), Hybrid Vector + Keyword Search, Inline Numbered Citations, Meera Raghavan v. Coastline Builders (fictional test case), Relevance Score Badge, Retrieved Context Chunks List (+5 more)

### Community 21 - "RabbitMQClient"
Cohesion: 0.15
Nodes (3): _attempt_of(), _message(), RabbitMQClient

### Community 22 - "Answer generation (rag.py, Gemini via OpenAI SDK)"
Cohesion: 0.50
Nodes (4): Google Gemini LLM, Run offline with Qwen2.5-3B via llama.cpp, Answer generation (rag.py, Gemini via OpenAI SDK), Rate limits (per user 6/min, 200/day; LLM 10/min per process, in memory)

### Community 23 - "Search Answer Screenshot"
Cohesion: 0.20
Nodes (12): Architecture: React, FastAPI, RabbitMQ, workers, Postgres, Gemini, Privacy via user_id filter, API reference (/api auth, documents, search, health, ready), Chunker (chunker.py, 800/120 RecursiveCharacterTextSplitter), Embeddings (all-MiniLM-L6-v2, 384-d, fastembed), Ingest worker (ingest_worker.py), Deploying with Neon, PDF extraction (pdf_extract.py, PyMuPDF) (+4 more)

### Community 24 - "CI Step Definitions"
Cohesion: 0.22
Nodes (9): Project Overview HTML (source of PDF), Improvements list, Overview sections: problem, approach, architecture, pipeline, walkthrough, measurement, improvements, Automated test tiers, PDF source README, Render overview.html to PDF via Playwright Chromium (render.js), GitHub Actions CI pipeline, Known limitations and improvements (OCR, page numbers, Redis cache, idempotent worker) (+1 more)

### Community 25 - "AI Judicial Research Assistant"
Cohesion: 0.21
Nodes (12): AI Judicial Research Assistant, AI Search Screen - User Isolation Demo (Second User), Filter Case ID (All My Cases), Query: COVID-19 pandemic excuse for possession delay, Empty Answer (I could not find that in your documents), Hybrid Vector + Keyword Search, Retrieved Context Chunks (0), Second User (logged-in account) (+4 more)

### Community 26 - "Documentation must match the code"
Cohesion: 0.25
Nodes (9): CLAUDE.md project instructions, Documentation must match the code, graphify knowledge graph rules, Branch main-9v676o vs main, Session handoff, Open items: tuning on dev, spot-check 30 questions, merge approval, Redis leftovers, Standing rules: docs updated in same commit, approval for architecture changes, Test non-idempotence: test_register_login_me 409 if alice exists (+1 more)

### Community 27 - "depends_on"
Cohesion: 0.28
Nodes (9): depends_on, migrate, postgres, rabbitmq, condition, depends_on, condition, condition (+1 more)

### Community 28 - "AI Search Page (AI Judicial Research Assistant)"
Cohesion: 0.24
Nodes (11): AI Search Page (AI Judicial Research Assistant), Filter Case ID Dropdown, COVID-19 Force Majeure Possession Delay, Hybrid Vector + Keyword Search, Meera Raghavan v. Coastline Builders, Retrieved Context Chunks List, Search Query Form (Run Search), Synthesized RAG Answer Panel (+3 more)

### Community 29 - "Compose Backend Env Vars"
Cohesion: 0.19
Nodes (13): baseQueryWithAuth(), CreateDocumentRequest, Document, LoginRequest, NO_REFRESH_URLS, rawBaseQuery, refreshSession(), RegisterRequest (+5 more)

### Community 30 - "steps"
Cohesion: 0.26
Nodes (14): steps, steps, steps, name, runs-on, steps, steps, steps (+6 more)

### Community 31 - "auth.py"
Cohesion: 0.10
Nodes (4): get_current_user(), get_db(), lifespan(), CC-062 Sessions

### Community 32 - "Eval README"
Cohesion: 0.20
Nodes (10): Caveat: machine-written questions only partly human-checked, CAP corpus (Caselaw Access Project Georgia opinions), Dataset: 13 judgments, 376 chunks, 150 questions, Eval README, Metrics: context_precision, context_recall, hit@5, mrr@10, ndcg@10, Precision ceiling ~0.27, Question types exact/paraphrase/multi_chunk/unanswerable, Relevance: chunk holds >=50% of evidence quote (+2 more)

### Community 33 - "Hybrid retrieval (hybrid_search.py)"
Cohesion: 0.17
Nodes (17): V0 legacy (cosine + ts_rank_cd, frozen legacy.py), V1 dense only, V3 RRF(dense,BM25), V4 RRF + re-rank (shipped), V5 dense + re-rank, Variants V0-V5, Retrieval evaluation summary (test split), Latency: v0 p50 2 ms vs v4 p50 667 ms (+9 more)

### Community 34 - "environment"
Cohesion: 0.31
Nodes (11): environment, APP_ENV, CORS_ORIGINS, DATABASE_URL, DEBUG, EMBEDDING_CACHE_DIR, JWT_SECRET_KEY, RABBITMQ_URL (+3 more)

### Community 35 - "Compose Build Config"
Cohesion: 0.22
Nodes (10): Document Card with Pages Read (30/60) and PENDING Status, OCR Re-upload Recommendation, Partial Scan Warning Screen (Documents page), Queue Ingestion Job Action, Scanned Pages Warning Banner, Text Layer Detection (scanned page detection), Top Navigation (Dashboard, Documents, AI Search, Settings), Upload Case File Panel (+2 more)

### Community 36 - "ci.yml"
Cohesion: 0.13
Nodes (16): jget(), api_smoke.sh script, check(), sec_headers(), nginx_test.sh script, concurrency, cancel-in-progress, group (+8 more)

### Community 37 - "CI Functional Job"
Cohesion: 0.24
Nodes (10): Coastline Builders Pvt. Ltd. (respondent), Delay Interest at 9% p.a., Issue: COVID-19 Excusing Possession Delay, Force Majeure Clause 14, High Court of Judicature at Northgate, Meera Raghavan v. Coastline Builders Pvt. Ltd. (fictional judgment), Meera Raghavan (appellant), Order: appeal partly allowed, 12% default interest (+2 more)

### Community 38 - "Tickets"
Cohesion: 0.04
Nodes (57): test_quota_counts_real_rows(), CC-005 JWT and auth-library hardening, CC-011 PDF upload validation, CC-012 PDF per-page extraction report, CC-013 List, get, delete, retry documents with owner isolation, CC-014 Upload and storage abuse limits, CC-016 Make the functional suite repeatable, CC-021 Idempotent ingestion (no duplicate chunks) (+49 more)

### Community 39 - "context"
Cohesion: 0.33
Nodes (9): build, context, dockerfile, build, build, build, x-backend-build, build (+1 more)

### Community 40 - "Compose Volumes & Redis"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 41 - "authSlice.ts"
Cohesion: 0.18
Nodes (7): Navbar(), closeMenu(), handleLogout(), authSlice, AuthState, initialState, User

### Community 42 - "environment"
Cohesion: 0.08
Nodes (23): depends_on, environment, fake-llm, GEMINI_API_KEY, GEMINI_BASE_URL, LLM_MAX_RETRIES, LLM_REQUESTS_PER_MINUTE, LOGIN_RATE_LIMIT_PER_MINUTE (+15 more)

### Community 43 - "services"
Cohesion: 0.15
Nodes (12): command, container_name, image, restart, container_name, image, ports, services (+4 more)

### Community 44 - "postgres"
Cohesion: 0.15
Nodes (13): services, POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports (+5 more)

### Community 45 - "Plan: Case Compass RAG Judicial AI Platform"
Cohesion: 0.29
Nodes (6): Learn Mode (study/flashcards), MediQuery Navigator (medical RAG project spec), User-Scoped RAG for Medical Documents, Plan: Case Compass RAG Judicial AI Platform, Redis Session/Cache Layer (planned), Plan Verification Steps

### Community 46 - "sweep_once"
Cohesion: 0.12
Nodes (15): sweep_once(), api(), fake_models(), make_doc(), _row(), session_factory(), _sweep_concurrently(), publish() (+7 more)

### Community 47 - "Compose Backend Service"
Cohesion: 0.40
Nodes (5): container_name, image, mem_limit, ports, backend

### Community 48 - "Compose RabbitMQ Service"
Cohesion: 0.29
Nodes (7): RABBITMQ_DEFAULT_PASS, RABBITMQ_DEFAULT_USER, container_name, environment, image, ports, rabbitmq

### Community 49 - "Compose Healthchecks"
Cohesion: 0.50
Nodes (9): interval, retries, start_period, test, timeout, healthcheck, healthcheck, healthcheck (+1 more)

### Community 50 - "Login Screenshot"
Cohesion: 0.33
Nodes (7): Email/Password Authentication, Judicial Documents, Login Form (email + password, Sign In), CaseCompass Login Page Screenshot, RAG Search, Register Now Link, Top Navbar (CaseCompass logo, Login/Register buttons)

### Community 51 - "Register Screenshot"
Cohesion: 0.33
Nodes (7): CaseCompass Brand, Dark Theme UI Design, Register Page Screenshot, Registration Form (Create Account), Sign In Link, Top Navigation Bar, User-Isolated AI Legal Research

### Community 52 - "CI Frontend Job"
Cohesion: 0.25
Nodes (8): scripts, build, dev, lint, preview, test, test:coverage, typecheck

### Community 53 - "backend-fast"
Cohesion: 0.25
Nodes (8): defaults, name, runs-on, defaults, run, defaults, backend-fast, working-directory

### Community 54 - "backend-functional"
Cohesion: 0.20
Nodes (10): env, name, needs, runs-on, DATABASE_URL, JWT_SECRET_KEY, RABBITMQ_URL, REDIS_URL (+2 more)

### Community 55 - "CI Env Vars"
Cohesion: 0.40
Nodes (5): Okapi BM25 in SQL, RAGAS before/after table, Retrieval stage: dense + BM25, RRF, cross-encoder, Case Compass README, RAGAS retrieval evaluation (V0-V5)

### Community 56 - "Favicon Branding"
Cohesion: 0.40
Nodes (5): Brand Blue #3b82f6, CaseCompass Brand Identity (navigation/guidance metaphor), Compass Dial Ring, CaseCompass Favicon (Compass Logo), Compass Needle (diagonal rhombus)

### Community 57 - "json"
Cohesion: 0.16
Nodes (6): check(), norm(), evaluate(), load_waivers(), main(), missing_required()

### Community 66 - "test_rabbitmq.py"
Cohesion: 0.15
Nodes (18): _by_key(), _client(), FakeChannel, FakeMessage, _noop(), test_consume_sets_prefetch_and_declares_queues(), test_malformed_json_goes_to_dlq_and_is_acked(), test_message_is_requeued_if_dead_lettering_itself_fails() (+10 more)

### Community 68 - "test_sweep_stops_the_batch_when_the_database_is_unreachable"
Cohesion: 0.25
Nodes (3): _DownDb, test_sweep_stops_the_batch_when_the_database_is_unreachable(), factory()

### Community 70 - "jobs"
Cohesion: 0.14
Nodes (15): name, runs-on, env, name, runs-on, timeout-minutes, env, name (+7 more)

### Community 74 - "ingest_worker.py"
Cohesion: 0.16
Nodes (11): _claim(), _Claim, _embed_with_heartbeat(), _fail(), _heartbeat(), process_document(), _reason(), _recently_touched() (+3 more)

### Community 76 - "test_ingest_worker_db.py"
Cohesion: 0.19
Nodes (6): _chunk_count(), test_document_deleted_while_embedding_leaves_no_orphans(), test_embedding_failure_leaves_failed_status_and_zero_chunks(), test_migration_0004_removes_existing_duplicates_and_roundtrips(), test_processing_twice_leaves_exactly_one_set_of_chunks(), test_sweeper_selects_only_old_pending_and_processing()

### Community 77 - "test_auth_routes.py"
Cohesion: 0.09
Nodes (20): _all_routes(), _cookie_client(), _login(), _protected_routes(), test_cookie_read_needs_no_origin(), test_cookie_write_with_allowed_origin_passes_csrf(), test_cookie_write_with_foreign_origin_is_403(), test_cookie_write_without_origin_is_403() (+12 more)

### Community 78 - "test_requeue.py"
Cohesion: 0.10
Nodes (23): cfg(), _Ctx, _doc(), FakeDb, _run(), go(), test_broker_down_leaves_document_pending_and_counts_the_error(), test_decode_error_fails_that_document_only() (+15 more)

### Community 79 - "test_jwt.py"
Cohesion: 0.17
Nodes (20): _b64(), _claims(), _forge(), _get(), test_alg_none_rejected(), test_alg_none_with_non_empty_signature_rejected(), test_baseline_valid_token_is_accepted(), test_expired_token_rejected() (+12 more)

### Community 80 - "test_a1b_tester.py"
Cohesion: 0.11
Nodes (12): failure_state(), ingest_state(), mark_failed_raw(), meta_dict(), parse_attempts(), public_failure_reason(), valid_extraction(), _handle_doc() (+4 more)

### Community 81 - "helpers.tsx"
Cohesion: 0.16
Nodes (17): @testing-library/react@^16.0.0, @testing-library/user-event@^14.6.15, vitest@^1.3.0, createStore(), denied, renderApp(), user, Call (+9 more)

### Community 82 - "uuid"
Cohesion: 0.30
Nodes (9): User, account(), _login_cookies(), _register_login_me(), test_cookie_session_refresh_rotation_and_logout(), test_deleted_user_token_is_rejected(), test_duplicate_register_is_409(), test_expired_refresh_token_is_rejected() (+1 more)

### Community 83 - "test_hardening.py"
Cohesion: 0.09
Nodes (14): boom_client(), _check_no_store(), _Db, reg(), _Result, test_api_csp_is_locked_down_on_json_responses(), test_auth_responses_are_no_store(), test_cors_preflight_allowed_origin() (+6 more)

### Community 84 - "schemas/document.py"
Cohesion: 0.19
Nodes (9): DocumentRead, ExtractionReport, SearchHit, SearchRequest, SearchResponse, _ok(), setup(), test_per_user_minute_limit_returns_429() (+1 more)

### Community 85 - "Rules"
Cohesion: 0.12
Nodes (15): 1. Answer first, 2. Kill ceremony, 3. Short word, 4. Articles optional, meaning never, 5. One idea per sentence, 6. Payload verbatim, 7. Tool runs: bounded status, 8. User's language (+7 more)

### Community 86 - "test_a1c_retest_db.py"
Cohesion: 0.07
Nodes (37): create_app(), app(), client(), _auth(), client(), _exists(), _insert(), _new_user() (+29 more)

### Community 87 - "_HeartbeatTimer"
Cohesion: 0.20
Nodes (5): _HeartbeatTimer, _max_processing_seconds(), test_huge_processing_max_seconds_does_not_crash_the_timer(), test_processing_max_seconds_zero_means_three_times_the_timeout(), test_processing_deadline_defaults_to_three_times_the_timeout_and_is_configurable()

### Community 88 - "SlidingWindowLimiter"
Cohesion: 0.16
Nodes (11): SlidingWindowLimiter, FakeClock, test_allows_up_to_limit_then_blocks(), test_check_does_not_record_and_clear_forgets(), test_check_with_limit_zero_is_off(), test_keys_are_independent(), test_rejected_hits_are_not_counted(), test_window_slides() (+3 more)

### Community 89 - "FakeDB"
Cohesion: 0.14
Nodes (4): env(), FakeDB, FakeResult, user()

### Community 90 - "build_messages"
Cohesion: 0.21
Nodes (8): build_messages(), _escape_passage(), test_delimiters_inside_passage_are_neutralised(), test_passages_are_fenced_in_user_message_and_query_follows(), test_passages_are_numbered_individually(), test_system_prompt_does_not_contain_passages(), test_system_prompt_marks_passages_untrusted_and_keeps_grounding(), CC-042 Prompt-injection hardening of the answer prompt

### Community 91 - "Rules"
Cohesion: 0.15
Nodes (12): 1. Fragments, 2. One word when one word is enough, 3. Each fact once, 4. Cut conjunctions only when order survives, 5. Tool runs, 6. Never perform, Floor, Persistence (+4 more)

### Community 92 - "documents.py"
Cohesion: 0.05
Nodes (43): _check_quota(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _persist(), _queue() (+35 more)

### Community 93 - "embeddings.py"
Cohesion: 0.09
Nodes (12): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, _clear_cache(), _FakeEmbedder (+4 more)

### Community 94 - "chunk_text"
Cohesion: 0.29
Nodes (4): chunk_text(), test_chunk_empty_input_returns_empty(), test_chunk_long_text_splits_into_multiple(), test_chunk_short_text_returns_single_chunk()

### Community 95 - "security.py"
Cohesion: 0.33
Nodes (5): hash_password(), _pw_bytes(), verify_password(), test_long_password_is_handled_like_before(), test_password_hash_verifies()

### Community 97 - "Case Compass requirements and tickets"
Cohesion: 0.12
Nodes (15): Batch 0 - hygiene (serial, small, do first), Batch A - independent, run in parallel, Batch B - after Batch A merged, Batch C - after A1, A3 merged, Batch D - integration, serial, last, Batch E - blocked on the Gemini key, Binding decisions from the owner, Case Compass requirements and tickets (+7 more)

### Community 98 - "report.py"
Cohesion: 0.32
Nodes (3): boot_ci(), load(), main()

### Community 99 - "auth_tokens.py"
Cohesion: 0.29
Nodes (5): RefreshToken, hash_token(), issue_refresh_token(), revoke_refresh_token(), rotate_refresh_token()

### Community 100 - "test_undecodable_rows.py"
Cohesion: 0.12
Nodes (4): api(), FakeDb, _row(), test_list_falls_back_on_recursion_error()

### Community 101 - "requeue.py"
Cohesion: 0.19
Nodes (10): _load_stuck(), _stuck_filter(), _stuck_ids(), select_and_update(), _sweep_one(), test_a_hung_embedding_call_is_eventually_treated_as_stuck(), hung_embed(), db() (+2 more)

### Community 102 - "e2e/package.json"
Cohesion: 0.17
Nodes (9): description, devDependencies, @playwright/test@1.49.1, name, private, scripts, test, version (+1 more)

### Community 103 - "rabbitmq.py"
Cohesion: 0.15
Nodes (7): redact_url(), setup_logging(), main(), _sweep_forever(), _main(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

### Community 104 - "Okapi BM25 in SQL"
Cohesion: 0.40
Nodes (6): V2 BM25 only, Hybrid retrieval build: dense 50 + BM25 50 -> RRF k=60 -> rerank 30 -> 5, Migration 0003_bm25_columns.py, Okapi BM25 in SQL, Data model: users, documents, document_chunks, Alembic migrations 0001 initial, 0002 HNSW, 0003 BM25 columns

### Community 106 - "with"
Cohesion: 0.15
Nodes (13): with, cache, cache-dependency-path, cache-from, cache-to, context, enable-cache, if-no-files-found (+5 more)

### Community 108 - "test_pip_audit_gate.py"
Cohesion: 0.24
Nodes (5): test_expired_waiver_fails_again(), test_report_missing_the_app_dependencies_is_flagged(), test_waived_finding_passes(), test_waiver_for_other_id_does_not_cover_new_advisory(), _waiver()

### Community 110 - ".connect_with_retry"
Cohesion: 0.15
Nodes (9): FakeConnection, _flaky_connect(), fake_connect_robust(), test_connect_is_idempotent(), fake_connect_robust(), test_connect_with_retry_does_not_swallow_other_errors(), test_connect_with_retry_gives_up_after_the_timeout(), test_connect_with_retry_timeout_zero_is_a_single_attempt() (+1 more)

### Community 111 - "schemas/user.py"
Cohesion: 0.15
Nodes (8): Token, UserCreate, UserLogin, UserRead, test_login_works_for_account_stored_with_capitals(), test_full_name_over_255_is_422_not_500(), CC-001 Register a user, CC-054 Input validation gaps

### Community 120 - "frontend"
Cohesion: 0.29
Nodes (7): condition, backend, container_name, depends_on, mem_limit, ports, frontend

### Community 123 - "security_headers"
Cohesion: 0.18
Nodes (5): unhandled_exception_handler(), security_headers(), SecurityHeadersMiddleware, send_with_headers(), CC-053 Error handler, CORS and security headers

### Community 124 - "worker"
Cohesion: 0.22
Nodes (10): env_file, path, required, worker, command, container_name, env_file, image (+2 more)

### Community 125 - "DocumentCreate"
Cohesion: 0.22
Nodes (4): _all_finite(), _depth(), DocumentCreate, test_metadata_validator_direct()

### Community 126 - "answer_question"
Cohesion: 0.20
Nodes (3): search(), answer_question(), CC-040 Grounded answer generation with citations

### Community 127 - "steps"
Cohesion: 0.50
Nodes (4): name, runs-on, steps, frontend

### Community 128 - "LLMUnavailableError"
Cohesion: 0.33
Nodes (4): LLMUnavailableError, test_llm_failure_returns_friendly_error(), _fail(), CC-041 LLM call resilience

### Community 130 - "test_garbage_ingest_metadata_neither_breaks_worker_nor_sweeper"
Cohesion: 0.33
Nodes (4): _attempts(), test_concurrent_duplicate_delivery_does_not_burn_an_attempt(), slow_embed(), test_garbage_ingest_metadata_neither_breaks_worker_nor_sweeper()

### Community 131 - "make_doc"
Cohesion: 0.33
Nodes (5): fake_models(), make_doc(), _make(), session_factory(), user_id()

### Community 132 - "_insert_raw_meta"
Cohesion: 0.33
Nodes (3): _insert_raw_meta(), test_non_dict_doc_metadata_is_ingested(), test_worker_fails_undecodable_row_without_retry_loop()

### Community 133 - "FakeClient"
Cohesion: 0.33
Nodes (3): FakeClient, use_client(), _use()

### Community 134 - "test_undecodable_attempts_row_is_failed_alone_by_the_sweeper"
Cohesion: 0.40
Nodes (3): test_sweep_once_requeues_and_is_repeatable(), publish(), test_undecodable_attempts_row_is_failed_alone_by_the_sweeper()

## Ambiguous Edges - Review These
- `COVID-19 Force Majeure Possession Delay` → `Meera Raghavan v. Coastline Builders`  [AMBIGUOUS]
  docs/screenshots/05-search-answer.jpg · relation: conceptually_related_to

## Knowledge Gaps
- **68 isolated node(s):** `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useLogoutUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `case-compass-backend`, `Data model: users, documents, document_chunks`, `Document Status (READY)`, `384-dim HuggingFace Embeddings` (+63 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 866 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **35 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Tickets` connect `Tickets` to `LLMUnavailableError`, `Case Compass requirements and tickets`, `Project Overview PDF Concepts`, `pytest`, `login`, `test_auth_routes.py`, `schemas/user.py`, `test_jwt.py`, `SlidingWindowLimiter`, `build_messages`, `security_headers`, `documents.py`, `embeddings.py`, `answer_question`, `auth.py`?**
  _High betweenness centrality (0.038) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `sweep_once()` (e.g. with `Document` and `select_and_update()`) actually correct?**
  _`sweep_once()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useLogoutUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `case-compass-backend`, `Data model: users, documents, document_chunks` to the rest of the system?**
  _68 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Project Overview PDF Concepts` be split into smaller, more focused modules?**
  _Cohesion score 0.058823529411764705 - nodes in this community are weakly interconnected._
- **Why does `sweep_once()` connect `sweep_once` to `sqlalchemy`, `test_garbage_ingest_metadata_neither_breaks_worker_nor_sweeper`, `test_sweep_stops_the_batch_when_the_database_is_unreachable`, `requeue.py`, `test_undecodable_attempts_row_is_failed_alone_by_the_sweeper`, `rabbitmq.py`, `ingest_worker.py`, `test_ingest_worker_db.py`, `test_requeue.py`, `test_a1b_tester.py`, `test_a1c_retest_db.py`, `documents.py`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Should `pytest` be split into smaller, more focused modules?**
  _Cohesion score 0.05087719298245614 - nodes in this community are weakly interconnected._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `COVID-19 Force Majeure Possession Delay` and `Meera Raghavan v. Coastline Builders`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._