# Graph Report - agent-adb8f62171319f0eb  (2026-12-20)

## Corpus Check
- 238 files · ~195,335 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 28 file(s) not represented in the graph (top: .jsonl 14, (none) 8, .conf 2)

## Summary
- 2896 nodes · 6302 edges · 184 communities (139 shown, 45 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 421 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `08531f47`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- auth.py
- test_rag_llm.py
- uuid
- run.py
- test_cases_route.py
- pytest
- App.tsx
- test_health.py
- Sliding-Window Rate Limiter
- test_a3_retest_fixes.py
- test_a3_tester.py
- Upload Route Tests
- Dashboard Screenshot
- test_upload_route.py
- main.tsx
- test_ingest_worker.py
- Welcome Hero Panel
- PdfExtractionError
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
- apiSlice.ts
- steps
- config.py
- Eval README
- Hybrid retrieval (hybrid_search.py)
- environment
- Compose Build Config
- ci.yml
- CI Functional Job
- Tickets
- context
- Compose Volumes & Redis
- Settings
- environment
- services
- postgres
- Plan: Case Compass RAG Judicial AI Platform
- CaseDetail.tsx
- Compose Backend Service
- Compose RabbitMQ Service
- Compose Healthchecks
- Login Screenshot
- Register Screenshot
- test_undecodable_rows.py
- backend-fast
- backend-functional
- CI Env Vars
- Favicon Branding
- test_a3_retest2.py
- browser_check.js
- Vite Env Types
- API Package
- Core Package
- test_rabbitmq.py
- time
- jobs
- ingest_worker.py
- case-compass-backend
- test_ingest_worker_db.py
- test_auth_routes.py
- test_requeue.py
- test_jwt.py
- sweep_once
- helpers.tsx
- test_auth_flow.py
- test_hardening.py
- extract_pdf_text_isolated
- Rules
- test_a1c_retest_db.py
- test_a1b_retest.py
- SlidingWindowLimiter
- themeSlice.ts
- build_messages
- Rules
- test_documents_create.py
- .store
- chunk_text
- search.py
- FakeIterator
- Case Compass requirements and tickets
- gate_with
- test_b2_tester_db.py
- documents.py
- FakeSession
- e2e/package.json
- requeue.py
- Okapi BM25 in SQL
- test_redis_cache_db.py
- with
- FakeExchange
- test_pip_audit_gate.py
- test_redis_gate.py
- .connect_with_retry
- schemas/document.py
- retry_delay_seconds
- _HeartbeatTimer
- browser-1/README.md
- cloud-setup.sh
- RedisGate
- theme-contrast.test.ts
- frontend
- test_a1b_tester.py
- test_security.py
- upload_route
- worker
- test_search_cache_route.py
- redis_support.py
- login
- json
- Follow-up defects raised by testers
- test_a1b_tester_db.py
- pdf_isolation.py
- cache.py
- test_query_cache.py
- test_a3_fixes.py
- test_env_example.py
- test_cache_invalidation_hooks.py
- A3/README.md
- ._check_production_safety
- schemas/user.py
- datetime
- A3-retest/README.md
- B2 independent tester evidence (Dashboard, Case detail, Settings and theme)
- on
- test_a3_tester_db.py
- FakeDB
- test_timer_thread_heartbeats_during_one_slow_batch
- B2 independent retest evidence (fixes for T-B2-1..5)
- security_headers
- rag.py
- get_current_user
- test_empty_case_id_is_not_a_case
- echo_llm.py
- _has_unfinished_documents
- B2/README.md
- {
  useRegisterUserMutation,
  useLoginUserMutation,
  useLogoutUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useGetCasesQuery,
  useGetCaseQuery,
  useGetSystemInfoQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}
- LLMUnavailableError
- B1 independent tester: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed)
- scripts
- report.py
- create_access_token
- test_redis_config.py
- Pipeline
- Ordered build plan
- asyncio
- CC-061 Query cache
- _FakeDB
- _Pipeline
- _FlakyOnce
- FakeClient
- _NoEvictionFull
- physical_check.sh
- B1 evidence: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed as Won't do)
- valid_extraction
- unit/conftest.py
- setup
- CC-063 Shared rate-limit counters
- test_timer_beats_before_the_deadline_and_stops_after_it

## God Nodes (most connected - your core abstractions)
1. `Tickets` - 73 edges
2. `SlidingWindowLimiter` - 44 edges
3. `Follow-up defects raised by testers` - 38 edges
4. `gate_with()` - 35 edges
5. `sweep_once()` - 35 edges
6. `create_access_token()` - 33 edges
7. `Store` - 32 edges
8. `get_current_user()` - 31 edges
9. `_doc()` - 31 edges
10. `Settings` - 30 edges

## Surprising Connections (you probably didn't know these)
- `CC-022 Re-queue stuck documents` --references--> `_queue()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `CC-013 List, get, delete, retry documents with owner isolation` --references--> `_get_owned()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `Not tested` --references--> `LLMUnavailableError`  [INFERRED]
  docs/test-evidence/B1-tester/README.md → backend/app/services/rag.py
- `Setup` --references--> `process_document()`  [INFERRED]
  docs/test-evidence/B1/README.md → backend/app/workers/ingest_worker.py
- `Verification runs (2026-12-20, this worktree)` --references--> `test_register_login_me()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_auth_flow.py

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

## Communities (184 total, 45 thin omitted)

### Community 0 - "auth.py"
Cohesion: 0.11
Nodes (10): Base, TimestampMixin, DocumentChunk, RefreshToken, User, hash_token(), issue_refresh_token(), revoke_refresh_token() (+2 more)

### Community 1 - "test_rag_llm.py"
Cohesion: 0.31
Nodes (10): _generate(), _reply(), _status_error(), test_bad_request_maps_to_502(), test_missing_api_key_is_reported_not_crashed(), test_outgoing_calls_are_capped(), test_rate_limit_maps_to_503_with_retry_after(), test_server_error_maps_to_503() (+2 more)

### Community 2 - "uuid"
Cohesion: 0.06
Nodes (33): rrf(), apply_rerank(), fuse(), hybrid_search(), retrieve_candidates(), RetrievedChunk, _model(), rerank() (+25 more)

### Community 3 - "run.py"
Cohesion: 0.05
Nodes (25): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, attach_references(), chunk_spans() (+17 more)

### Community 4 - "test_cases_route.py"
Cohesion: 0.06
Nodes (22): get_case(), list_cases(), summarize(), _summary_rows(), cache_stats(), system_info(), CacheStats, CaseDetail (+14 more)

### Community 5 - "pytest"
Cohesion: 0.21
Nodes (13): _normalise(), verify_csrf(), _request(), test_allowed_origin_passes(), test_foreign_origin_rejected(), test_foreign_referer_rejected(), test_missing_origin_and_referer_rejected(), test_origin_null_rejected() (+5 more)

### Community 6 - "App.tsx"
Cohesion: 0.14
Nodes (20): App(), useAppDispatch(), useAppSelector, ProtectedRoute(), Navbar(), closeMenu(), handleLogout(), MODES (+12 more)

### Community 7 - "test_health.py"
Cohesion: 0.13
Nodes (9): health(), ready(), _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint() (+1 more)

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.07
Nodes (38): devDependencies, eslint@^10.17.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1, globals@^17.15.0, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0 (+30 more)

### Community 9 - "test_a3_retest_fixes.py"
Cohesion: 0.08
Nodes (23): max_output_bytes(), _compose_backend_limit_mb(), _dockerfile_web_concurrency(), _slow_ok(), test_default_pdf_budget_fits_the_backend_container_limit(), test_env_example_defaults_match_the_code_defaults(), test_hang_up_kills_the_running_reader(), gone() (+15 more)

### Community 10 - "test_a3_tester.py"
Cohesion: 0.10
Nodes (8): api(), _bomb_pdf(), _FakeDb, _loop_gaps_during(), _pdf(), _repeated_kids_pdf(), test_pdf_bomb_neither_freezes_the_loop_nor_outlives_the_time_box(), test_upload_malformed_page_tree_is_422()

### Community 11 - "Upload Route Tests"
Cohesion: 0.25
Nodes (10): _doc(), _real_doc(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_failed_document_returns_short_fixed_reason_not_internals(), test_failure_reason_survives_garbage_metadata(), test_non_failed_document_has_no_failure_reason(), test_retry_failed_document_requeues() (+2 more)

### Community 12 - "Dashboard Screenshot"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 13 - "test_upload_route.py"
Cohesion: 0.12
Nodes (14): FakeDb, _pdf(), test_blank_case_id_is_stored_as_no_case(), test_create_document_drops_client_supplied_ingest_key(), test_nul_in_case_id_is_422(), test_save_and_queue_strips_ingest_key_for_every_caller(), test_upload_blank_pdf(), test_upload_non_pdf_content() (+6 more)

### Community 14 - "main.tsx"
Cohesion: 0.20
Nodes (8): dependencies, lucide-react@^1.94.0, react@^19.3.1, react-dom@^19.3.1, react-redux@^9.1.0, react-router-dom@^7.18.8, store, react-dom

### Community 15 - "test_ingest_worker.py"
Cohesion: 0.11
Nodes (32): TransientError, test_a_failed_ingestion_does_not_bump(), test_finishing_ingestion_bumps_the_owners_version(), _doc(), Store, test_attempts_already_exhausted_fails_without_embedding(), test_database_error_on_write_is_transient(), test_database_outage_outside_the_write_phase_is_transient() (+24 more)

### Community 16 - "Welcome Hero Panel"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 17 - "PdfExtractionError"
Cohesion: 0.09
Nodes (24): extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, apply_limits(), main(), prefer_as_oom_victim(), run() (+16 more)

### Community 18 - "Documents.tsx"
Cohesion: 0.19
Nodes (8): ExtractionReport, Documents(), handleDelete(), handleRetry(), handleUpload(), formatSize(), describeSkippedPages(), formatPageList()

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

### Community 29 - "apiSlice.ts"
Cohesion: 0.09
Nodes (26): @reduxjs/toolkit@^2.2.0, apiSlice, baseQueryWithAuth(), CaseDetail, CaseSummary, CreateDocumentRequest, Document, LoginRequest (+18 more)

### Community 30 - "steps"
Cohesion: 0.36
Nodes (12): steps, steps, steps, steps, steps, steps, steps, if (+4 more)

### Community 31 - "config.py"
Cohesion: 0.10
Nodes (4): create_app(), lifespan(), app(), client()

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
Cohesion: 0.19
Nodes (11): jget(), api_smoke.sh script, check(), sec_headers(), nginx_test.sh script, concurrency, cancel-in-progress, group (+3 more)

### Community 37 - "CI Functional Job"
Cohesion: 0.24
Nodes (10): Coastline Builders Pvt. Ltd. (respondent), Delay Interest at 9% p.a., Issue: COVID-19 Excusing Possession Delay, Force Majeure Clause 14, High Court of Judicature at Northgate, Meera Raghavan v. Coastline Builders Pvt. Ltd. (fictional judgment), Meera Raghavan (appellant), Order: appeal partly allowed, 12% default interest (+2 more)

### Community 38 - "Tickets"
Cohesion: 0.04
Nodes (53): CC-005 JWT and auth-library hardening, CC-011 PDF upload validation, CC-012 PDF per-page extraction report, CC-013 List, get, delete, retry documents with owner isolation, CC-021 Idempotent ingestion (no duplicate chunks), CC-022 Re-queue stuck documents, CC-023 Consumer failure handling, CC-024 RabbitMQ client behaviour (+45 more)

### Community 39 - "context"
Cohesion: 0.33
Nodes (9): build, context, dockerfile, build, build, build, x-backend-build, build (+1 more)

### Community 40 - "Compose Volumes & Redis"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 41 - "Settings"
Cohesion: 0.21
Nodes (12): get_settings(), Settings, test_cors_origins_accepts_comma_separated(), test_cors_origins_accepts_json_list(), test_database_url_uses_psycopg_driver(), test_jwt_algorithm_must_be_an_hmac_algorithm(), test_production_accepts_safe_config(), test_production_rejects_debug() (+4 more)

### Community 42 - "environment"
Cohesion: 0.08
Nodes (23): depends_on, environment, fake-llm, GEMINI_API_KEY, GEMINI_BASE_URL, LLM_MAX_RETRIES, LLM_REQUESTS_PER_MINUTE, LOGIN_RATE_LIMIT_PER_MINUTE (+15 more)

### Community 43 - "services"
Cohesion: 0.15
Nodes (12): command, container_name, image, restart, command, container_name, image, services (+4 more)

### Community 44 - "postgres"
Cohesion: 0.15
Nodes (13): services, POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports (+5 more)

### Community 45 - "Plan: Case Compass RAG Judicial AI Platform"
Cohesion: 0.29
Nodes (6): Learn Mode (study/flashcards), MediQuery Navigator (medical RAG project spec), User-Scoped RAG for Medical Documents, Plan: Case Compass RAG Judicial AI Platform, Redis Session/Cache Layer (planned), Plan Verification Steps

### Community 46 - "CaseDetail.tsx"
Cohesion: 0.14
Nodes (10): CLASS, StatusBadge(), ACTIVE, CaseDetail(), STATUS_ORDER, ACTIVE, Dashboard(), STATUS_ORDER (+2 more)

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

### Community 52 - "test_undecodable_rows.py"
Cohesion: 0.12
Nodes (4): api(), FakeDb, _row(), test_list_falls_back_on_recursion_error()

### Community 53 - "backend-fast"
Cohesion: 0.18
Nodes (11): defaults, name, runs-on, defaults, run, defaults, name, runs-on (+3 more)

### Community 54 - "backend-functional"
Cohesion: 0.20
Nodes (10): env, name, needs, runs-on, DATABASE_URL, JWT_SECRET_KEY, RABBITMQ_URL, REDIS_URL (+2 more)

### Community 55 - "CI Env Vars"
Cohesion: 0.40
Nodes (5): Okapi BM25 in SQL, RAGAS before/after table, Retrieval stage: dense + BM25, RRF, cross-encoder, Case Compass README, RAGAS retrieval evaluation (V0-V5)

### Community 56 - "Favicon Branding"
Cohesion: 0.40
Nodes (5): Brand Blue #3b82f6, CaseCompass Brand Identity (navigation/guidance metaphor), Compass Dial Ring, CaseCompass Favicon (Compass Logo), Compass Needle (diagonal rhombus)

### Community 57 - "test_a3_retest2.py"
Cohesion: 0.21
Nodes (6): _nginx_x_forwarded_for(), test_client_ip_behind_the_shipped_nginx_cannot_be_forged(), app(), call(), test_memory_budget_counts_every_process_in_the_backend_container(), test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader()

### Community 58 - "browser_check.js"
Cohesion: 0.15
Nodes (8): { chromium }, [base, email, password, out, redisPid], { chromium }, { execSync }, fs, log, path, pdf

### Community 66 - "test_rabbitmq.py"
Cohesion: 0.15
Nodes (18): _by_key(), _client(), FakeChannel, FakeMessage, _noop(), test_consume_sets_prefetch_and_declares_queues(), test_malformed_json_goes_to_dlq_and_is_acked(), test_message_is_requeued_if_dead_lettering_itself_fails() (+10 more)

### Community 68 - "time"
Cohesion: 0.11
Nodes (11): cosine(), main(), summary(), timed(), paste(), search(), upload(), user() (+3 more)

### Community 70 - "jobs"
Cohesion: 0.12
Nodes (18): name, runs-on, name, runs-on, env, name, runs-on, timeout-minutes (+10 more)

### Community 74 - "ingest_worker.py"
Cohesion: 0.12
Nodes (15): _claim(), _Claim, _embed_with_heartbeat(), _fail(), handle_message(), _heartbeat(), InvalidMessageError, main() (+7 more)

### Community 76 - "test_ingest_worker_db.py"
Cohesion: 0.08
Nodes (20): _attempts(), _chunk_count(), fake_models(), _insert_raw_meta(), make_doc(), _make(), session_factory(), test_concurrent_duplicate_delivery_does_not_burn_an_attempt() (+12 more)

### Community 77 - "test_auth_routes.py"
Cohesion: 0.09
Nodes (20): _all_routes(), _cookie_client(), _login(), _protected_routes(), test_cookie_read_needs_no_origin(), test_cookie_write_with_allowed_origin_passes_csrf(), test_cookie_write_with_foreign_origin_is_403(), test_cookie_write_without_origin_is_403() (+12 more)

### Community 78 - "test_requeue.py"
Cohesion: 0.10
Nodes (23): cfg(), _Ctx, _doc(), FakeDb, _run(), go(), test_broker_down_leaves_document_pending_and_counts_the_error(), test_decode_error_fails_that_document_only() (+15 more)

### Community 79 - "test_jwt.py"
Cohesion: 0.18
Nodes (20): _b64(), _claims(), _forge(), _get(), test_alg_none_rejected(), test_alg_none_with_non_empty_signature_rejected(), test_baseline_valid_token_is_accepted(), test_expired_token_rejected() (+12 more)

### Community 80 - "sweep_once"
Cohesion: 0.20
Nodes (9): failure_state(), ingest_state(), mark_failed_raw(), meta_dict(), parse_attempts(), sweep_once(), _handle_doc(), select_and_update() (+1 more)

### Community 81 - "helpers.tsx"
Cohesion: 0.14
Nodes (22): createStore(), denied, renderApp(), user, user, detail(), mount(), render() (+14 more)

### Community 82 - "test_auth_flow.py"
Cohesion: 0.25
Nodes (10): account(), _login_cookies(), _register_login_me(), test_cookie_session_refresh_rotation_and_logout(), test_deleted_user_token_is_rejected(), test_duplicate_register_is_409(), test_expired_refresh_token_is_rejected(), test_register_login_me() (+2 more)

### Community 83 - "test_hardening.py"
Cohesion: 0.09
Nodes (14): boom_client(), _check_no_store(), _Db, reg(), _Result, test_api_csp_is_locked_down_on_json_responses(), test_auth_responses_are_no_store(), test_cors_preflight_allowed_origin() (+6 more)

### Community 84 - "extract_pdf_text_isolated"
Cohesion: 0.09
Nodes (21): extract_pdf_text_isolated(), scenario(), hog(), victim(), test_oversized_child_output_is_cut_off(), test_reader_child_does_not_get_the_api_secrets(), test_waiting_for_a_reader_slot_is_bounded(), one() (+13 more)

### Community 85 - "Rules"
Cohesion: 0.12
Nodes (15): 1. Answer first, 2. Kill ceremony, 3. Short word, 4. Articles optional, meaning never, 5. One idea per sentence, 6. Payload verbatim, 7. Tool runs: bounded status, 8. User's language (+7 more)

### Community 86 - "test_a1c_retest_db.py"
Cohesion: 0.08
Nodes (34): _auth(), client(), _exists(), _insert(), _new_user(), session_factory(), test_deeply_nested_metadata_does_not_break_the_list(), test_deeply_nested_pending_row_is_failed_not_left_pending() (+26 more)

### Community 87 - "test_a1b_retest.py"
Cohesion: 0.17
Nodes (10): api(), _post(), test_deadline_shorter_than_the_beat_interval_sends_no_beat(), test_deeply_nested_metadata_is_rejected_not_500(), test_huge_integer_in_metadata_is_rejected_not_500(), test_invalid_json_is_422_without_echo(), test_missing_field_and_wrong_type_report_every_error(), test_nested_non_finite_metadata_is_422() (+2 more)

### Community 88 - "SlidingWindowLimiter"
Cohesion: 0.12
Nodes (13): SlidingWindowLimiter, test_two_limiter_instances_share_one_real_redis(), FakeClock, test_a_limiter_without_a_name_never_touches_redis(), test_outage_falls_back_to_in_process_counting_and_still_limits(), test_allows_up_to_limit_then_blocks(), test_check_does_not_record_and_clear_forgets(), test_check_with_limit_zero_is_off() (+5 more)

### Community 89 - "themeSlice.ts"
Cohesion: 0.19
Nodes (12): handleTheme(), choose(), onKeyDown(), option(), initialTheme(), isMode(), readSavedTheme(), saveTheme() (+4 more)

### Community 90 - "build_messages"
Cohesion: 0.21
Nodes (8): build_messages(), _escape_passage(), test_delimiters_inside_passage_are_neutralised(), test_passages_are_fenced_in_user_message_and_query_follows(), test_passages_are_numbered_individually(), test_system_prompt_does_not_contain_passages(), test_system_prompt_marks_passages_untrusted_and_keeps_grounding(), CC-042 Prompt-injection hardening of the answer prompt

### Community 91 - "Rules"
Cohesion: 0.15
Nodes (12): 1. Fragments, 2. One word when one word is enough, 3. Each fact once, 4. Cut conjunctions only when order survives, 5. Tool runs, 6. Never perform, Floor, Persistence (+4 more)

### Community 92 - "test_documents_create.py"
Cohesion: 0.07
Nodes (28): test_creating_a_document_bumps_after_the_commit_and_before_queueing(), api(), _body(), FakeDb, _health_latency_during(), _pdf(), test_case_id_max_128_on_every_route(), test_create_broker_outage_still_201() (+20 more)

### Community 93 - ".store"
Cohesion: 0.19
Nodes (25): CacheContext, axis(), make_response(), _ctx(), seeded(), test_a_value_for_another_case_is_rejected(), test_a_value_planted_under_another_users_key_is_rejected(), test_an_evicted_version_key_never_brings_old_entries_back() (+17 more)

### Community 94 - "chunk_text"
Cohesion: 0.29
Nodes (4): chunk_text(), test_chunk_empty_input_returns_empty(), test_chunk_long_text_splits_into_multiple(), test_chunk_short_text_returns_single_chunk()

### Community 95 - "search.py"
Cohesion: 0.09
Nodes (10): upgrade(), upgrade(), get_db(), Document, _add(), _signed_in(), test_counts_and_isolation(), test_odd_case_ids_round_trip() (+2 more)

### Community 97 - "Case Compass requirements and tickets"
Cohesion: 0.22
Nodes (8): Binding decisions from the owner, Case Compass requirements and tickets, Open questions for the user, Owner answers and decisions (recorded), Proposals needing user approval, Status key, Summary, Verification runs (2026-12-20, this worktree)

### Community 98 - "gate_with"
Cohesion: 0.14
Nodes (23): fake_client(), gate_with(), backend(), Backend, test_allows_up_to_limit_then_blocks(), test_check_does_not_record_and_clear_forgets(), test_check_never_adds_hits(), test_clear_in_one_process_frees_the_key_for_all() (+15 more)

### Community 99 - "test_b2_tester_db.py"
Cohesion: 0.11
Nodes (10): no_publish(), origin(), test_blank_and_case_ids_stay_isolated_between_users(), test_invisible_only_case_id_is_no_case(), test_stored_unicode_blank_case_ids_are_not_cases(), _add(), _signed_in(), test_hostile_case_ids_are_isolated_and_never_500() (+2 more)

### Community 100 - "documents.py"
Cohesion: 0.13
Nodes (17): _check_quota(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _persist(), _queue() (+9 more)

### Community 101 - "FakeSession"
Cohesion: 0.11
Nodes (8): test_a_broken_bump_never_fails_the_ingestion(), worker(), run(), env(), run(), FakeSession, get(), test_unknown_document_is_skipped_without_raising()

### Community 102 - "e2e/package.json"
Cohesion: 0.17
Nodes (9): description, devDependencies, @playwright/test@1.49.1, name, private, scripts, test, version (+1 more)

### Community 103 - "requeue.py"
Cohesion: 0.10
Nodes (5): redact_url(), setup_logging(), _main(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

### Community 104 - "Okapi BM25 in SQL"
Cohesion: 0.40
Nodes (6): V2 BM25 only, Hybrid retrieval build: dense 50 + BM25 50 -> RRF k=60 -> rerank 30 -> 5, Migration 0003_bm25_columns.py, Okapi BM25 in SQL, Data model: users, documents, document_chunks, Alembic migrations 0001 initial, 0002 HNSW, 0003 BM25 columns

### Community 105 - "test_redis_cache_db.py"
Cohesion: 0.08
Nodes (9): _embed(), env(), add_document(), _free_port(), Llm, redis_url(), test_documents_still_ingesting_block_caching_until_the_worker_finishes(), test_redis_killed_mid_run_still_serves_searches() (+1 more)

### Community 106 - "with"
Cohesion: 0.15
Nodes (13): with, cache, cache-dependency-path, cache-from, cache-to, context, enable-cache, if-no-files-found (+5 more)

### Community 108 - "test_pip_audit_gate.py"
Cohesion: 0.24
Nodes (5): test_expired_waiver_fails_again(), test_report_missing_the_app_dependencies_is_flagged(), test_waived_finding_passes(), test_waiver_for_other_id_does_not_cover_new_advisory(), _waiver()

### Community 109 - "test_redis_gate.py"
Cohesion: 0.11
Nodes (14): RedisUnavailableError, DeadRedis, Clock, _Conn, _Engine, test_any_error_becomes_redis_unavailable_never_the_original(), test_circuit_breaker_skips_redis_during_the_cooldown_then_probes(), test_keys_are_namespaced_by_environment() (+6 more)

### Community 110 - ".connect_with_retry"
Cohesion: 0.15
Nodes (9): FakeConnection, _flaky_connect(), fake_connect_robust(), test_connect_is_idempotent(), fake_connect_robust(), test_connect_with_retry_does_not_swallow_other_errors(), test_connect_with_retry_gives_up_after_the_timeout(), test_connect_with_retry_timeout_zero_is_a_single_attempt() (+1 more)

### Community 111 - "schemas/document.py"
Cohesion: 0.09
Nodes (16): limit_error(), reject_nul(), _all_finite(), clean_case_id(), _depth(), DocumentCreate, DocumentRead, ExtractionReport (+8 more)

### Community 113 - "_HeartbeatTimer"
Cohesion: 0.20
Nodes (5): _HeartbeatTimer, _max_processing_seconds(), test_huge_processing_max_seconds_does_not_crash_the_timer(), test_processing_max_seconds_zero_means_three_times_the_timeout(), test_processing_deadline_defaults_to_three_times_the_timeout_and_is_configurable()

### Community 116 - "RedisGate"
Cohesion: 0.11
Nodes (7): _describe(), RedisGate, test_entries_have_a_ttl_and_keys_hold_no_question_text(), test_blank_url_counts_as_not_configured(), test_client_is_built_with_short_timeouts_no_retries_and_the_password(), test_no_url_means_disabled_and_every_call_raises(), CC-060 Redis client, configuration and health

### Community 119 - "theme-contrast.test.ts"
Cohesion: 0.18
Nodes (8): css, dark, light, lum(), over(), parse(), ratio(), RGB

### Community 120 - "frontend"
Cohesion: 0.29
Nodes (7): condition, backend, container_name, depends_on, mem_limit, ports, frontend

### Community 121 - "test_a1b_tester.py"
Cohesion: 0.12
Nodes (9): public_failure_reason(), api(), _DownDb, test_create_document_rejects_non_finite_metadata_numbers(), test_failure_reason_is_always_one_of_the_fixed_sentences(), test_failure_reason_survives_unhashable_code(), test_parse_attempts_odd_json_types(), test_sweep_stops_the_batch_when_the_database_is_unreachable() (+1 more)

### Community 122 - "test_security.py"
Cohesion: 0.18
Nodes (15): decode_access_token(), hash_password(), _pw_bytes(), verify_password(), test_default_access_token_lifetime_is_15_minutes(), test_each_token_has_a_unique_jti(), test_jwt_bad_token_returns_none(), test_jwt_roundtrip() (+7 more)

### Community 124 - "worker"
Cohesion: 0.22
Nodes (10): env_file, path, required, worker, command, container_name, env_file, image (+2 more)

### Community 125 - "test_search_cache_route.py"
Cohesion: 0.14
Nodes (22): _post(), test_a_hit_does_not_use_the_llm_limiter_but_does_use_the_user_limit(), test_a_hit_is_shown_under_the_question_as_asked(), test_a_question_below_the_threshold_is_a_miss_and_reuses_its_embedding(), test_cache_endpoint_with_redis_down_reports_this_process(), test_counts_and_the_cache_endpoint(), test_llm_error_is_not_cached(), test_not_found_and_empty_retrieval_are_not_cached() (+14 more)

### Community 126 - "redis_support.py"
Cohesion: 0.15
Nodes (8): _enforce_search_limits(), _retry_headers(), search(), _served(), SearchHit, SearchResponse, CachedAnswer, make_hit()

### Community 127 - "login"
Cohesion: 0.14
Nodes (11): _clear_auth_cookies(), _client_ip(), login(), logout(), me(), refresh(), register(), _set_auth_cookies() (+3 more)

### Community 128 - "json"
Cohesion: 0.14
Nodes (8): check(), norm(), evaluate(), load_waivers(), main(), missing_required(), cos(), main()

### Community 129 - "Follow-up defects raised by testers"
Cohesion: 0.13
Nodes (16): key_prefix(), QueryCache, test_nul_in_other_text_fields_is_not_a_500(), test_native_noise_on_stdout_and_stderr_never_reaches_the_parent(), test_pdf_reader_is_the_first_process_the_kernel_kills(), test_a_delete_after_one_redis_timeout_still_invalidates(), test_a_full_redis_that_refuses_the_bump_does_not_serve_the_old_answer(), test_a_poisoned_key_does_not_switch_shared_rate_limits_off() (+8 more)

### Community 130 - "test_a1b_tester_db.py"
Cohesion: 0.12
Nodes (14): api(), fake_models(), make_doc(), _row(), session_factory(), _sweep_concurrently(), publish(), run() (+6 more)

### Community 131 - "pdf_isolation.py"
Cohesion: 0.07
Nodes (18): _acquire_slot(), _admit(), _cancel(), child_environment(), _discard(), _empty_work_dir(), _feed(), _leave() (+10 more)

### Community 132 - "cache.py"
Cohesion: 0.13
Nodes (10): cosine(), _digest(), _Entry, normalise_question(), _pack(), _SemanticEntry, settings_fingerprint(), _unpack() (+2 more)

### Community 133 - "test_query_cache.py"
Cohesion: 0.14
Nodes (14): cacheable(), unit_vec(), _semantic_entry(), test_a_similarity_exactly_at_the_threshold_counts(), test_cacheable_rules(), test_changing_a_pipeline_setting_changes_the_fingerprint(), test_different_question_case_top_k_user_give_different_keys(), test_keys_hold_no_question_text_no_case_id_and_the_environment() (+6 more)

### Community 134 - "test_a3_fixes.py"
Cohesion: 0.11
Nodes (7): has_nul(), reject_nul_deep(), api(), _FakeDb, _pdf_bytes(), test_reject_nul_helpers(), test_upload_form_fields_with_nul_are_422()

### Community 135 - "test_env_example.py"
Cohesion: 0.47
Nodes (3): _listed_vars(), test_every_env_example_variable_is_a_setting(), test_every_setting_is_documented_in_env_example()

### Community 136 - "test_cache_invalidation_hooks.py"
Cohesion: 0.13
Nodes (9): events(), me(), test_a_document_deleted_during_processing_does_not_bump(), test_a_refused_retry_does_not_bump(), test_a_skipped_document_does_not_bump(), test_deleting_a_document_bumps_after_the_commit(), test_deleting_someone_elses_or_a_missing_document_does_not_bump(), test_retrying_a_failed_document_bumps() (+1 more)

### Community 141 - "schemas/user.py"
Cohesion: 0.13
Nodes (10): normalise_email(), Token, UserCreate, UserLogin, UserRead, test_login_works_for_account_stored_with_capitals(), test_normalise_email_matches_what_register_stores(), test_search_and_register_reject_nul() (+2 more)

### Community 142 - "datetime"
Cohesion: 0.20
Nodes (9): _load_stuck(), _stuck_filter(), _stuck_ids(), test_a_hung_embedding_call_is_eventually_treated_as_stuck(), hung_embed(), db(), test_sweeper_does_not_reset_a_slow_live_worker(), slow_embed() (+1 more)

### Community 144 - "B2 independent tester evidence (Dashboard, Case detail, Settings and theme)"
Cohesion: 0.40
Nodes (4): B2 independent tester evidence (Dashboard, Case detail, Settings and theme), Files, Results, Setup of the browser run

### Community 145 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

### Community 146 - "test_a3_tester_db.py"
Cohesion: 0.13
Nodes (6): tc(), test_nul_in_create_fields_is_not_500(), test_nul_in_search_and_login_and_upload_form_is_not_500(), test_parallel_uploads_at_last_slot_store_only_one(), test_submitted_text_never_reaches_the_log(), _user()

### Community 147 - "FakeDB"
Cohesion: 0.14
Nodes (4): env(), FakeDB, FakeResult, user()

### Community 149 - "B2 independent retest evidence (fixes for T-B2-1..5)"
Cohesion: 0.50
Nodes (3): B2 independent retest evidence (fixes for T-B2-1..5), Results, Setup

### Community 150 - "security_headers"
Cohesion: 0.18
Nodes (5): unhandled_exception_handler(), security_headers(), SecurityHeadersMiddleware, send_with_headers(), CC-053 Error handler, CORS and security headers

### Community 151 - "rag.py"
Cohesion: 0.20
Nodes (4): answer_question(), _get_client(), _retry_after(), test_client_uses_configured_timeout_and_retries()

### Community 152 - "get_current_user"
Cohesion: 0.20
Nodes (6): get_current_user(), _ok(), setup(), test_per_user_minute_limit_returns_429(), test_search_returns_answer(), CC-040 Grounded answer generation with citations

### Community 155 - "_has_unfinished_documents"
Cohesion: 0.22
Nodes (3): _has_unfinished_documents(), test_a_failing_unfinished_check_means_do_not_cache(), test_the_unfinished_check_is_scoped_to_the_case_of_the_search()

### Community 159 - "LLMUnavailableError"
Cohesion: 0.25
Nodes (6): LLMUnavailableError, test_llm_error_is_not_cached(), boom(), test_llm_failure_returns_friendly_error(), _fail(), CC-041 LLM call resilience

### Community 160 - "B1 independent tester: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed)"
Cohesion: 0.25
Nodes (7): B1 independent tester: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed), Browser walkthrough (Playwright, 1280 x 900), Findings by file, Latency (median / p95 in ms, 8 questions each, HTTP round trip on loopback; `latency.jsonl`), Not tested, Setup, Suites (branch as delivered, before the tester's tests)

### Community 161 - "scripts"
Cohesion: 0.25
Nodes (8): scripts, build, dev, lint, preview, test, test:coverage, typecheck

### Community 162 - "report.py"
Cohesion: 0.38
Nodes (3): boot_ci(), load(), main()

### Community 164 - "create_access_token"
Cohesion: 0.29
Nodes (5): create_access_token(), test_bearer_header_still_works_without_origin(), test_bearer_write_ignores_csrf(), test_cookie_alone_authenticates_a_read(), test_inactive_user_is_rejected()

### Community 165 - "test_redis_config.py"
Cohesion: 0.43
Nodes (4): _fresh(), test_defaults_redis_off_and_the_owner_approved_cache_policy(), test_out_of_range_values_are_refused_at_startup(), test_values_come_from_the_environment()

### Community 167 - "Ordered build plan"
Cohesion: 0.29
Nodes (7): Batch 0 - hygiene (serial, small, do first), Batch A - independent, run in parallel, Batch B - after Batch A merged, Batch C - after A1, A3 merged, Batch D - integration, serial, last, Batch E - blocked on the Gemini key, Ordered build plan

### Community 168 - "asyncio"
Cohesion: 0.67
Nodes (3): handle(), main(), pipe()

### Community 169 - "CC-061 Query cache"
Cohesion: 0.33
Nodes (5): test_another_user_never_gets_a_hit_and_never_sees_the_text(), test_delete_invalidates_and_deleted_text_is_gone(), cache(), rc(), CC-061 Query cache

### Community 173 - "FakeClient"
Cohesion: 0.33
Nodes (3): FakeClient, use_client(), _use()

### Community 175 - "physical_check.sh"
Cohesion: 0.70
Nodes (4): ready(), search(), physical_check.sh script, wait_ready_docs()

### Community 176 - "B1 evidence: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed as Won't do)"
Cohesion: 0.40
Nodes (4): B1 evidence: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed as Won't do), Files, Not shown, Setup

## Ambiguous Edges - Review These
- `COVID-19 Force Majeure Possession Delay` → `Meera Raghavan v. Coastline Builders`  [AMBIGUOUS]
  docs/screenshots/05-search-answer.jpg · relation: conceptually_related_to

## Knowledge Gaps
- **68 isolated node(s):** `case-compass-backend`, `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useLogoutUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useGetCasesQuery,
  useGetCaseQuery,
  useGetSystemInfoQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `Data model: users, documents, document_chunks`, `Document Status (READY)`, `384-dim HuggingFace Embeddings` (+63 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1147 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **45 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Tickets` connect `Tickets` to `uuid`, `run.py`, `._check_production_safety`, `schemas/user.py`, `security_headers`, `get_current_user`, `LLMUnavailableError`, `CC-061 Query cache`, `CC-063 Shared rate-limit counters`, `test_auth_routes.py`, `test_jwt.py`, `test_auth_flow.py`, `SlidingWindowLimiter`, `build_messages`, `test_documents_create.py`, `Case Compass requirements and tickets`, `documents.py`, `schemas/document.py`, `RedisGate`, `login`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `SlidingWindowLimiter` (e.g. with `RedisGate` and `RedisUnavailableError`) actually correct?**
  _`SlidingWindowLimiter` has 4 INFERRED edges - model-reasoned connections that need verification._
- **What connects `case-compass-backend`, `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useLogoutUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useGetCasesQuery,
  useGetCaseQuery,
  useGetSystemInfoQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `Data model: users, documents, document_chunks` to the rest of the system?**
  _68 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `auth.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11341463414634147 - nodes in this community are weakly interconnected._
- **Why does `Follow-up defects raised by testers` connect `Follow-up defects raised by testers` to `Case Compass requirements and tickets`, `run.py`, `documents.py`, `pdf_isolation.py`, `test_b2_tester_db.py`, `test_health.py`, `test_a3_retest_fixes.py`, `test_pip_audit_gate.py`, `test_requeue.py`, `schemas/document.py`, `sweep_once`, `PdfExtractionError`, `RedisGate`, `extract_pdf_text_isolated`, `test_a1c_retest_db.py`, `get_current_user`, `test_a1b_tester.py`, `test_a3_retest2.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Should `uuid` be split into smaller, more focused modules?**
  _Cohesion score 0.059676044330775786 - nodes in this community are weakly interconnected._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `COVID-19 Force Majeure Possession Delay` and `Meera Raghavan v. Coastline Builders`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._