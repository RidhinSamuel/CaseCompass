# Graph Report - agent-a313ad01a2c700ee8  (2026-12-20)

## Corpus Check
- 202 files · ~168,396 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 27 file(s) not represented in the graph (top: .jsonl 13, (none) 8, .conf 2)

## Summary
- 2469 nodes · 5035 edges · 159 communities (113 shown, 46 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 255 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `8be16e49`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- sqlalchemy
- test_rag_llm.py
- test_fusion.py
- json
- test_cases_route.py
- pytest
- App.tsx
- test_health.py
- Sliding-Window Rate Limiter
- test_a3_retest_fixes.py
- _repeated_kids_pdf
- Upload Route Tests
- Dashboard Screenshot
- unit
- store.ts
- test_ingest_worker.py
- Welcome Hero Panel
- extract_pdf_text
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
- documents.py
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
- render.js
- Vite Env Types
- API Package
- Core Package
- test_rabbitmq.py
- test_sweep_stops_the_batch_when_the_database_is_unreachable
- jobs
- process_document
- case-compass-backend
- test_ingest_worker_db.py
- test_auth_routes.py
- test_requeue.py
- test_jwt.py
- ingest_worker.py
- helpers.tsx
- test_auth_flow.py
- test_hardening.py
- PdfExtractionError
- Rules
- test_a1c_retest_db.py
- test_a1b_retest.py
- SlidingWindowLimiter
- themeSlice.ts
- re
- Rules
- test_documents_create.py
- embed_texts
- chunk_text
- uuid
- FakeIterator
- Case Compass requirements and tickets
- hybrid_search.py
- test_a3_tester_db.py
- Session
- FakeSession
- e2e/package.json
- redact_url
- Okapi BM25 in SQL
- _safe_read_rows
- with
- FakeExchange
- test_pip_audit_gate.py
- test_prompt_injection.py
- .connect_with_retry
- test_a3_fixes.py
- retry_delay_seconds
- _HeartbeatTimer
- browser-1/README.md
- cloud-setup.sh
- theme-contrast.test.ts
- frontend
- test_a1b_tester.py
- user
- upload_document
- worker
- test_hybrid_search.py
- answer_question
- _FakeDb
- api
- Follow-up defects raised by testers
- TransientError
- pdf_isolation.py
- pdf_worker.py
- handle_message
- _FakeDb
- test_env_example.py
- reranker.py
- A3/README.md
- ._check_production_safety
- test_login_works_for_account_stored_with_capitals
- CC-014 Upload and storage abuse limits
- A3-retest/README.md
- B2 independent tester evidence (Dashboard, Case detail, Settings and theme)
- on
- tc
- no_publish
- test_timer_thread_heartbeats_during_one_slow_batch
- B2 independent retest evidence (fixes for T-B2-1..5)
- test_empty_case_id_is_not_a_case
- api
- test_undecodable_row_is_marked_failed_once_not_retried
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

## God Nodes (most connected - your core abstractions)
1. `Tickets` - 73 edges
2. `sweep_once()` - 35 edges
3. `create_access_token()` - 33 edges
4. `PdfExtractionError` - 32 edges
5. `extract_pdf_text_isolated()` - 29 edges
6. `Follow-up defects raised by testers` - 29 edges
7. `Document` - 29 edges
8. `Settings` - 28 edges
9. `Store` - 28 edges
10. `get_current_user()` - 28 edges

## Surprising Connections (you probably didn't know these)
- `Verification runs (2026-12-20, this worktree)` --references--> `test_register_login_me()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_auth_flow.py
- `CC-062 Sessions` --references--> `get_current_user()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/deps.py
- `Okapi BM25 in SQL` --semantically_similar_to--> `Okapi BM25 in SQL`  [INFERRED] [semantically similar]
  docs/pdf-source/overview.html → README.md
- `CC-014 Upload and storage abuse limits` --references--> `_check_quota()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `CC-015 Database calls off the event loop` --references--> `_persist()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py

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

## Communities (159 total, 46 thin omitted)

### Community 0 - "sqlalchemy"
Cohesion: 0.12
Nodes (7): upgrade(), upgrade(), Base, TimestampMixin, DocumentChunk, Document, main()

### Community 1 - "test_rag_llm.py"
Cohesion: 0.10
Nodes (20): _generate(), _get_client(), LLMUnavailableError, _retry_after(), FakeClient, _reply(), _status_error(), test_bad_request_maps_to_502() (+12 more)

### Community 2 - "test_fusion.py"
Cohesion: 0.20
Nodes (11): rrf(), _chunk(), test_fuse_scores_are_between_zero_and_one(), test_fuse_single_branch_uses_that_branch_only(), test_rerank_failure_keeps_fused_order(), test_rerank_reorders_and_sets_scores(), test_reranker_returns_none_when_model_fails(), test_rrf_item_in_both_lists_beats_single_list_items() (+3 more)

### Community 3 - "json"
Cohesion: 0.06
Nodes (21): attach_references(), chunk_spans(), database_url(), load_corpus(), load_questions(), norm(), Question, split_of() (+13 more)

### Community 4 - "test_cases_route.py"
Cohesion: 0.08
Nodes (16): get_case(), list_cases(), summarize(), _summary_rows(), api(), FakeDb, FakeResult, test_case_detail_returns_documents() (+8 more)

### Community 5 - "pytest"
Cohesion: 0.26
Nodes (13): _normalise(), verify_csrf(), _request(), test_allowed_origin_passes(), test_foreign_origin_rejected(), test_foreign_referer_rejected(), test_missing_origin_and_referer_rejected(), test_origin_null_rejected() (+5 more)

### Community 6 - "App.tsx"
Cohesion: 0.14
Nodes (15): apiSlice, App(), useAppDispatch(), useAppSelector, ProtectedRoute(), Navbar(), closeMenu(), handleLogout() (+7 more)

### Community 7 - "test_health.py"
Cohesion: 0.13
Nodes (9): health(), ready(), _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint() (+1 more)

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.05
Nodes (46): devDependencies, eslint@^10.17.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1, globals@^17.15.0, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0 (+38 more)

### Community 9 - "test_a3_retest_fixes.py"
Cohesion: 0.09
Nodes (19): max_output_bytes(), _compose_backend_limit_mb(), _dockerfile_web_concurrency(), _slow_ok(), test_default_pdf_budget_fits_the_backend_container_limit(), test_env_example_defaults_match_the_code_defaults(), test_hang_up_kills_the_running_reader(), gone() (+11 more)

### Community 10 - "_repeated_kids_pdf"
Cohesion: 0.15
Nodes (7): _bomb_pdf(), _loop_gaps_during(), _pdf(), _repeated_kids_pdf(), test_malformed_page_tree_is_a_pdf_extraction_error(), test_pdf_bomb_neither_freezes_the_loop_nor_outlives_the_time_box(), test_upload_malformed_page_tree_is_422()

### Community 11 - "Upload Route Tests"
Cohesion: 0.12
Nodes (13): _doc(), FakeDb, _real_doc(), setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_failed_document_returns_short_fixed_reason_not_internals() (+5 more)

### Community 12 - "Dashboard Screenshot"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 13 - "unit"
Cohesion: 0.09
Nodes (14): FakeDb, _pdf(), test_blank_case_id_is_stored_as_no_case(), test_create_document_drops_client_supplied_ingest_key(), test_nul_in_case_id_is_422(), test_save_and_queue_strips_ingest_key_for_every_caller(), test_upload_blank_pdf(), test_upload_non_pdf_content() (+6 more)

### Community 14 - "store.ts"
Cohesion: 0.15
Nodes (14): dependencies, lucide-react@^1.94.0, react-dom@^19.3.1, react-redux@^9.1.0, react-router-dom@^7.18.8, @reduxjs/toolkit@^2.2.0, AppDispatch, AppStore (+6 more)

### Community 15 - "test_ingest_worker.py"
Cohesion: 0.16
Nodes (25): _doc(), Store, test_attempts_already_exhausted_fails_without_embedding(), test_database_error_on_write_is_transient(), test_database_outage_outside_the_write_phase_is_transient(), test_document_deleted_during_processing_ends_cleanly_without_orphans(), test_embedding_failure_marks_failed_with_reason_and_no_chunks(), test_empty_text_becomes_ready_with_zero_chunks() (+17 more)

### Community 16 - "Welcome Hero Panel"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 17 - "extract_pdf_text"
Cohesion: 0.16
Nodes (13): extract_pdf_text(), ExtractionReport, _image_coverage(), _make_pdf(), _scan_pixmap(), test_blank_and_photo_pages_are_reported(), test_blank_pdf_raises(), test_extracts_text_and_page_count() (+5 more)

### Community 18 - "Documents.tsx"
Cohesion: 0.15
Nodes (11): ExtractionReport, onUpload(), Documents(), handleDelete(), handleRetry(), handleUpload(), formatSize(), handleSubmit() (+3 more)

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
Cohesion: 0.15
Nodes (16): baseQueryWithAuth(), CaseDetail, CaseSummary, CreateDocumentRequest, Document, LoginRequest, NO_REFRESH_URLS, rawBaseQuery (+8 more)

### Community 30 - "steps"
Cohesion: 0.36
Nodes (12): steps, steps, steps, steps, steps, steps, steps, if (+4 more)

### Community 31 - "documents.py"
Cohesion: 0.07
Nodes (10): get_current_user(), has_nul(), get_db(), lifespan(), User, SearchResponse, _ok(), setup() (+2 more)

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
Nodes (52): CC-005 JWT and auth-library hardening, CC-012 PDF per-page extraction report, CC-021 Idempotent ingestion (no duplicate chunks), CC-023 Consumer failure handling, CC-024 RabbitMQ client behaviour, CC-025 Chunking, CC-026 Embeddings, CC-030 Hybrid SQL: dense + BM25 candidates (+44 more)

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
Nodes (12): command, container_name, image, restart, container_name, image, ports, services (+4 more)

### Community 44 - "postgres"
Cohesion: 0.15
Nodes (13): services, POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports (+5 more)

### Community 45 - "Plan: Case Compass RAG Judicial AI Platform"
Cohesion: 0.29
Nodes (6): Learn Mode (study/flashcards), MediQuery Navigator (medical RAG project spec), User-Scoped RAG for Medical Documents, Plan: Case Compass RAG Judicial AI Platform, Redis Session/Cache Layer (planned), Plan Verification Steps

### Community 46 - "CaseDetail.tsx"
Cohesion: 0.12
Nodes (13): react@^19.3.1, CLASS, StatusBadge(), ACTIVE, STATUS_ORDER, ACTIVE, Dashboard(), STATUS_ORDER (+5 more)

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
Cohesion: 0.11
Nodes (7): system_info(), CaseDetail, CaseSummary, SystemInfo, DocumentRead, _row(), test_list_falls_back_on_recursion_error()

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
Cohesion: 0.14
Nodes (8): check(), norm(), _nginx_x_forwarded_for(), test_client_ip_behind_the_shipped_nginx_cannot_be_forged(), app(), call(), test_memory_budget_counts_every_process_in_the_backend_container(), test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader()

### Community 66 - "test_rabbitmq.py"
Cohesion: 0.17
Nodes (16): _by_key(), _client(), FakeChannel, FakeMessage, _noop(), test_consume_sets_prefetch_and_declares_queues(), test_malformed_json_goes_to_dlq_and_is_acked(), test_message_is_requeued_if_dead_lettering_itself_fails() (+8 more)

### Community 68 - "test_sweep_stops_the_batch_when_the_database_is_unreachable"
Cohesion: 0.25
Nodes (3): _DownDb, test_sweep_stops_the_batch_when_the_database_is_unreachable(), factory()

### Community 70 - "jobs"
Cohesion: 0.12
Nodes (18): name, runs-on, name, runs-on, env, name, runs-on, timeout-minutes (+10 more)

### Community 74 - "process_document"
Cohesion: 0.15
Nodes (11): _claim(), _Claim, _embed_with_heartbeat(), _fail(), _heartbeat(), process_document(), _reason(), _recently_touched() (+3 more)

### Community 76 - "test_ingest_worker_db.py"
Cohesion: 0.06
Nodes (28): _stuck_ids(), test_a_hung_embedding_call_is_eventually_treated_as_stuck(), hung_embed(), db(), _attempts(), _chunk_count(), fake_models(), _insert_raw_meta() (+20 more)

### Community 77 - "test_auth_routes.py"
Cohesion: 0.05
Nodes (28): _all_routes(), _cookie_client(), env(), FakeDB, FakeResult, _login(), _protected_routes(), test_bearer_header_still_works_without_origin() (+20 more)

### Community 78 - "test_requeue.py"
Cohesion: 0.12
Nodes (22): cfg(), _Ctx, _doc(), FakeDb, _run(), go(), test_broker_down_leaves_document_pending_and_counts_the_error(), test_decode_error_fails_that_document_only() (+14 more)

### Community 79 - "test_jwt.py"
Cohesion: 0.05
Nodes (50): create_access_token(), decode_access_token(), verify_password(), api(), fake_models(), make_doc(), _row(), session_factory() (+42 more)

### Community 80 - "ingest_worker.py"
Cohesion: 0.08
Nodes (16): setup_logging(), failure_state(), ingest_state(), mark_failed_raw(), meta_dict(), parse_attempts(), valid_extraction(), main() (+8 more)

### Community 81 - "helpers.tsx"
Cohesion: 0.13
Nodes (23): createStore(), CaseDetail(), Login(), handleSubmit(), denied, renderApp(), user, detail() (+15 more)

### Community 82 - "test_auth_flow.py"
Cohesion: 0.17
Nodes (14): RefreshToken, hash_token(), issue_refresh_token(), revoke_refresh_token(), rotate_refresh_token(), _login_cookies(), _register_login_me(), test_cookie_session_refresh_rotation_and_logout() (+6 more)

### Community 83 - "test_hardening.py"
Cohesion: 0.09
Nodes (14): boom_client(), _check_no_store(), _Db, reg(), _Result, test_api_csp_is_locked_down_on_json_responses(), test_auth_responses_are_no_store(), test_cors_preflight_allowed_origin() (+6 more)

### Community 84 - "PdfExtractionError"
Cohesion: 0.13
Nodes (19): PdfExtractionError, extract_pdf_text_isolated(), scenario(), hog(), victim(), test_route_passes_user_and_disconnect_check(), spy(), test_waiting_request_gets_busy_503_after_the_queue_wait() (+11 more)

### Community 85 - "Rules"
Cohesion: 0.12
Nodes (15): 1. Answer first, 2. Kill ceremony, 3. Short word, 4. Articles optional, meaning never, 5. One idea per sentence, 6. Payload verbatim, 7. Tool runs: bounded status, 8. User's language (+7 more)

### Community 86 - "test_a1c_retest_db.py"
Cohesion: 0.05
Nodes (42): create_app(), unhandled_exception_handler(), security_headers(), SecurityHeadersMiddleware, send_with_headers(), app(), client(), _auth() (+34 more)

### Community 87 - "test_a1b_retest.py"
Cohesion: 0.16
Nodes (10): api(), _post(), test_deadline_shorter_than_the_beat_interval_sends_no_beat(), test_deeply_nested_metadata_is_rejected_not_500(), test_huge_integer_in_metadata_is_rejected_not_500(), test_invalid_json_is_422_without_echo(), test_missing_field_and_wrong_type_report_every_error(), test_nested_non_finite_metadata_is_422() (+2 more)

### Community 88 - "SlidingWindowLimiter"
Cohesion: 0.07
Nodes (21): _clear_auth_cookies(), _client_ip(), login(), logout(), me(), refresh(), register(), _set_auth_cookies() (+13 more)

### Community 89 - "themeSlice.ts"
Cohesion: 0.19
Nodes (14): handleTheme(), MODES, ThemeToggle(), choose(), onKeyDown(), option(), initialTheme(), isMode() (+6 more)

### Community 90 - "re"
Cohesion: 0.20
Nodes (8): build_messages(), _escape_passage(), test_delimiters_inside_passage_are_neutralised(), test_passages_are_fenced_in_user_message_and_query_follows(), test_passages_are_numbered_individually(), test_system_prompt_does_not_contain_passages(), test_system_prompt_marks_passages_untrusted_and_keeps_grounding(), CC-042 Prompt-injection hardening of the answer prompt

### Community 91 - "Rules"
Cohesion: 0.15
Nodes (12): 1. Fragments, 2. One word when one word is enough, 3. Each fact once, 4. Cut conjunctions only when order survives, 5. Tool runs, 6. Never perform, Floor, Persistence (+4 more)

### Community 92 - "test_documents_create.py"
Cohesion: 0.08
Nodes (27): api(), _body(), FakeDb, _health_latency_during(), _pdf(), test_case_id_max_128_on_every_route(), test_create_broker_outage_still_201(), test_create_does_not_block_event_loop() (+19 more)

### Community 93 - "embed_texts"
Cohesion: 0.08
Nodes (12): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, _clear_cache(), _FakeEmbedder (+4 more)

### Community 94 - "chunk_text"
Cohesion: 0.29
Nodes (4): chunk_text(), test_chunk_empty_input_returns_empty(), test_chunk_long_text_splits_into_multiple(), test_chunk_short_text_returns_single_chunk()

### Community 95 - "uuid"
Cohesion: 0.14
Nodes (9): hash_password(), _pw_bytes(), account(), _add(), _signed_in(), test_counts_and_isolation(), test_odd_case_ids_round_trip(), two_users() (+1 more)

### Community 97 - "Case Compass requirements and tickets"
Cohesion: 0.12
Nodes (15): Batch 0 - hygiene (serial, small, do first), Batch A - independent, run in parallel, Batch B - after Batch A merged, Batch C - after A1, A3 merged, Batch D - integration, serial, last, Batch E - blocked on the Gemini key, Binding decisions from the owner, Case Compass requirements and tickets (+7 more)

### Community 98 - "hybrid_search.py"
Cohesion: 0.21
Nodes (7): apply_rerank(), fuse(), hybrid_search(), retrieve_candidates(), get_variant(), search(), CC-032 Cross-encoder re-ranker with fallback

### Community 99 - "test_a3_tester_db.py"
Cohesion: 0.07
Nodes (11): test_nul_in_create_fields_is_not_500(), test_nul_in_search_and_login_and_upload_form_is_not_500(), test_parallel_uploads_at_last_slot_store_only_one(), test_submitted_text_never_reaches_the_log(), _user(), test_blank_and_case_ids_stay_isolated_between_users(), _add(), _signed_in() (+3 more)

### Community 100 - "Session"
Cohesion: 0.17
Nodes (11): _check_quota(), create_document(), delete_document(), _get_owned(), _persist(), _requeue_failed(), retry_document(), _save_and_queue() (+3 more)

### Community 101 - "FakeSession"
Cohesion: 0.12
Nodes (5): env(), run(), FakeSession, get(), test_unknown_document_is_skipped_without_raising()

### Community 102 - "e2e/package.json"
Cohesion: 0.17
Nodes (9): description, devDependencies, @playwright/test@1.49.1, name, private, scripts, test, version (+1 more)

### Community 103 - "redact_url"
Cohesion: 0.43
Nodes (3): redact_url(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

### Community 104 - "Okapi BM25 in SQL"
Cohesion: 0.40
Nodes (6): V2 BM25 only, Hybrid retrieval build: dense 50 + BM25 50 -> RRF k=60 -> rerank 30 -> 5, Migration 0003_bm25_columns.py, Okapi BM25 in SQL, Data model: users, documents, document_chunks, Alembic migrations 0001 initial, 0002 HNSW, 0003 BM25 columns

### Community 105 - "_safe_read_rows"
Cohesion: 0.24
Nodes (7): get_document(), list_documents(), _queue(), _reset_undecodable(), _retry_undecodable(), _safe_read_rows(), CC-022 Re-queue stuck documents

### Community 106 - "with"
Cohesion: 0.15
Nodes (13): with, cache, cache-dependency-path, cache-from, cache-to, context, enable-cache, if-no-files-found (+5 more)

### Community 108 - "test_pip_audit_gate.py"
Cohesion: 0.24
Nodes (5): test_expired_waiver_fails_again(), test_report_missing_the_app_dependencies_is_flagged(), test_waived_finding_passes(), test_waiver_for_other_id_does_not_cover_new_advisory(), _waiver()

### Community 109 - "test_prompt_injection.py"
Cohesion: 0.19
Nodes (5): RetrievedChunk, RecordingClient, run(), _run(), test_hostile_text_only_inside_single_fenced_block()

### Community 110 - ".connect_with_retry"
Cohesion: 0.15
Nodes (9): FakeConnection, _flaky_connect(), fake_connect_robust(), test_connect_is_idempotent(), fake_connect_robust(), test_connect_with_retry_does_not_swallow_other_errors(), test_connect_with_retry_gives_up_after_the_timeout(), test_connect_with_retry_timeout_zero_is_a_single_attempt() (+1 more)

### Community 111 - "test_a3_fixes.py"
Cohesion: 0.06
Nodes (26): limit_error(), reject_nul(), reject_nul_deep(), _all_finite(), clean_case_id(), _depth(), DocumentCreate, ExtractionReport (+18 more)

### Community 113 - "_HeartbeatTimer"
Cohesion: 0.17
Nodes (6): _HeartbeatTimer, _max_processing_seconds(), test_huge_processing_max_seconds_does_not_crash_the_timer(), test_processing_max_seconds_zero_means_three_times_the_timeout(), test_processing_deadline_defaults_to_three_times_the_timeout_and_is_configurable(), test_timer_beats_before_the_deadline_and_stops_after_it()

### Community 119 - "theme-contrast.test.ts"
Cohesion: 0.18
Nodes (8): css, dark, light, lum(), over(), parse(), ratio(), RGB

### Community 120 - "frontend"
Cohesion: 0.29
Nodes (7): condition, backend, container_name, depends_on, mem_limit, ports, frontend

### Community 121 - "test_a1b_tester.py"
Cohesion: 0.24
Nodes (5): public_failure_reason(), test_create_document_rejects_non_finite_metadata_numbers(), test_failure_reason_is_always_one_of_the_fixed_sentences(), test_failure_reason_survives_unhashable_code(), test_parse_attempts_odd_json_types()

### Community 123 - "upload_document"
Cohesion: 0.18
Nodes (4): upload_document(), upload_route(), post(), CC-011 PDF upload validation

### Community 124 - "worker"
Cohesion: 0.22
Nodes (10): env_file, path, required, worker, command, container_name, env_file, image (+2 more)

### Community 125 - "test_hybrid_search.py"
Cohesion: 0.33
Nodes (7): _reference_bm25(), _seed(), test_bm25_ranking_matches_reference_and_ignores_other_users(), test_case_filter_scopes_both_branches(), test_keyword_only_hit_survives_fusion(), test_long_question_matches_with_any_term(), _vec()

### Community 126 - "answer_question"
Cohesion: 0.18
Nodes (5): _enforce_search_limits(), _retry_headers(), search(), answer_question(), CC-040 Grounded answer generation with citations

### Community 129 - "Follow-up defects raised by testers"
Cohesion: 0.09
Nodes (17): child_environment(), worker_command(), test_invisible_only_case_id_is_no_case(), test_nul_in_other_text_fields_is_not_a_500(), test_stored_unicode_blank_case_ids_are_not_cases(), test_child_environment_holds_only_safe_variables(), test_native_noise_on_stdout_and_stderr_never_reaches_the_parent(), test_real_worker_command_ignores_dotenv_and_parent_environment() (+9 more)

### Community 130 - "TransientError"
Cohesion: 0.40
Nodes (3): TransientError, handler(), handler()

### Community 131 - "pdf_isolation.py"
Cohesion: 0.08
Nodes (15): _acquire_slot(), _admit(), _cancel(), _discard(), _empty_work_dir(), _feed(), _leave(), PdfClientGoneError (+7 more)

### Community 132 - "pdf_worker.py"
Cohesion: 0.18
Nodes (8): apply_limits(), main(), prefer_as_oom_victim(), run(), run_as_process(), test_apply_limits_zero_is_a_noop(), test_worker_memory_error_is_a_plain_error(), test_worker_run_and_main_protocol()

### Community 133 - "handle_message"
Cohesion: 0.25
Nodes (5): handle_message(), InvalidMessageError, test_handle_message_processes_the_document(), test_handle_message_rejects_missing_or_bad_document_id(), test_invalid_message_error_truncates_the_payload()

### Community 135 - "test_env_example.py"
Cohesion: 0.47
Nodes (3): _listed_vars(), test_every_env_example_variable_is_a_setting(), test_every_setting_is_documented_in_env_example()

### Community 144 - "B2 independent tester evidence (Dashboard, Case detail, Settings and theme)"
Cohesion: 0.40
Nodes (4): B2 independent tester evidence (Dashboard, Case detail, Settings and theme), Files, Results, Setup of the browser run

### Community 145 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

### Community 149 - "B2 independent retest evidence (fixes for T-B2-1..5)"
Cohesion: 0.50
Nodes (3): B2 independent retest evidence (fixes for T-B2-1..5), Results, Setup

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
  useGetCasesQuery,
  useGetCaseQuery,
  useGetSystemInfoQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `case-compass-backend`, `Data model: users, documents, document_chunks`, `Document Status (READY)`, `384-dim HuggingFace Embeddings` (+63 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1020 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **46 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Tickets` connect `Tickets` to `Case Compass requirements and tickets`, `hybrid_search.py`, `test_rag_llm.py`, `Session`, `_safe_read_rows`, `._check_production_safety`, `test_auth_routes.py`, `CC-014 Upload and storage abuse limits`, `test_login_works_for_account_stored_with_capitals`, `test_jwt.py`, `test_auth_flow.py`, `test_a1c_retest_db.py`, `SlidingWindowLimiter`, `re`, `upload_document`, `test_documents_create.py`, `embed_texts`, `answer_question`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `sweep_once()` (e.g. with `Document` and `select_and_update()`) actually correct?**
  _`sweep_once()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `{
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
}`, `case-compass-backend`, `Data model: users, documents, document_chunks` to the rest of the system?**
  _68 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `sqlalchemy` be split into smaller, more focused modules?**
  _Cohesion score 0.11806543385490754 - nodes in this community are weakly interconnected._
- **Why does `get_current_user()` connect `documents.py` to `test_cases_route.py`, `pytest`, `Tickets`, `test_a3_retest_fixes.py`, `Upload Route Tests`, `test_auth_routes.py`, `test_jwt.py`, `test_a3_fixes.py`, `test_hardening.py`, `test_undecodable_rows.py`, `test_a1b_retest.py`, `test_a1b_tester.py`, `test_documents_create.py`, `uuid`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
- **Should `test_rag_llm.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0967741935483871 - nodes in this community are weakly interconnected._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `COVID-19 Force Majeure Possession Delay` and `Meera Raghavan v. Coastline Builders`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._