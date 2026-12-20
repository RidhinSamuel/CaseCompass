# Graph Report - agent-a9362d54c21273284  (2026-12-20)

## Corpus Check
- 274 files · ~226,236 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 35 file(s) not represented in the graph (top: .jsonl 20, (none) 8, .conf 2)

## Summary
- 3243 nodes · 7159 edges · 198 communities (157 shown, 41 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 498 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `3ab69033`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- sqlalchemy
- test_rag_llm.py
- test_fusion.py
- run.py
- test_cases_route.py
- Settings
- App.tsx
- main.py
- Sliding-Window Rate Limiter
- test_a3_retest_fixes.py
- test_a3_tester.py
- Upload Route Tests
- Dashboard Screenshot
- test_upload_route.py
- dependencies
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
- test_b1_fixes.py
- environment
- services
- postgres
- Plan: Case Compass RAG Judicial AI Platform
- test_query_cache.py
- Compose Backend Service
- Compose RabbitMQ Service
- Compose Healthchecks
- Login Screenshot
- Register Screenshot
- cases.py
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
- test_auth_flow.py
- test_hardening.py
- extract_pdf_text_isolated
- Rules
- test_a1c_retest_db.py
- search.py
- test_a3d_proxy_and_pdf_fairness.py
- themeSlice.ts
- build_messages
- Rules
- test_documents_create.py
- _get_model
- chunk_text
- test_cases_db.py
- FakeIterator
- Case Compass requirements and tickets
- hybrid_search.py
- test_b2_tester_db.py
- documents.py
- asyncio
- e2e/package.json
- logging.py
- Okapi BM25 in SQL
- SlidingWindowLimiter
- with
- FakeExchange
- test_pip_audit_gate.py
- types
- .connect_with_retry
- test_a3_fixes.py
- create_access_token
- _HeartbeatTimer
- browser-1/README.md
- cloud-setup.sh
- QueryCache
- theme-contrast.test.ts
- frontend
- sweep_once
- config.py
- fair.py
- worker
- datetime
- _has_unfinished_documents
- json
- RedisGate
- Follow-up defects raised by testers
- FakeDB
- pdf_isolation.py
- pdf_worker.py
- genpdf.py
- _FakeDb
- echo_llm.py
- PdfReaderBusyError
- security.py
- test_search_cache_route.py
- A3/README.md
- Retest evidence: ticket A3d (defects T-A3-11, T-A3-12, T-A3-13)
- time
- measure_slow_redis.py
- A3-retest/README.md
- B2 independent tester evidence (Dashboard, Case detail, Settings and theme)
- on
- test_a3_tester_db.py
- _FakeDB
- uuid
- B2 independent retest evidence (fixes for T-B2-1..5)
- mut.sh
- test_redis_cache_db.py
- make_hit
- login
- pytest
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
- FakeSession
- create_app
- test_b1_retest_db.py
- test_a1b_retest.py
- test_cache_invalidation_hooks.py
- LLMUnavailableError
- _Db
- security_headers
- test_a1b_retest_db.py
- test_b2_retest_db.py
- _free_port
- BlockingLlm
- env
- test_embeddings.py
- test_hung_embedding_is_recovered_by_the_sweeper_and_can_be_retried
- _search_in_thread
- scripts
- test_redis_config.py
- Ordered build plan
- B1 retest: query cache and shared limits (T-B1-1 to T-B1-9)
- test_env_example.py
- legacy.py
- CC-061 Query cache
- cache
- migrate
- physical_check.sh
- B1 evidence: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed as Won't do)
- ._check_production_safety
- test_timer_thread_heartbeats_during_one_slow_batch
- retry_delay_seconds
- rerank
- test_empty_case_id_is_not_a_case
- CC-063 Shared rate-limit counters

## God Nodes (most connected - your core abstractions)
1. `Tickets` - 73 edges
2. `User` - 55 edges
3. `Follow-up defects raised by testers` - 53 edges
4. `SlidingWindowLimiter` - 47 edges
5. `QueryCache` - 45 edges
6. `gate_with()` - 45 edges
7. `extract_pdf_text_isolated()` - 42 edges
8. `axis()` - 41 edges
9. `fake_client()` - 40 edges
10. `make_response()` - 37 edges

## Surprising Connections (you probably didn't know these)
- `CC-022 Re-queue stuck documents` --references--> `_queue()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `CC-013 List, get, delete, retry documents with owner isolation` --references--> `_get_owned()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `Setup` --references--> `process_document()`  [INFERRED]
  docs/test-evidence/B1/README.md → backend/app/workers/ingest_worker.py
- `CC-060 Redis client, configuration and health` --references--> `test_entries_have_a_ttl_and_keys_hold_no_question_text()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_redis_cache_db.py
- `Follow-up defects raised by testers` --references--> `test_every_key_the_cache_and_the_limiters_write_has_a_ttl()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_redis_cache_db.py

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

## Communities (198 total, 41 thin omitted)

### Community 0 - "sqlalchemy"
Cohesion: 0.08
Nodes (10): upgrade(), upgrade(), upgrade(), Base, TimestampMixin, DocumentChunk, Document, main() (+2 more)

### Community 1 - "test_rag_llm.py"
Cohesion: 0.13
Nodes (16): _generate(), _get_client(), _retry_after(), FakeClient, _reply(), _status_error(), test_bad_request_maps_to_502(), test_client_uses_configured_timeout_and_retries() (+8 more)

### Community 2 - "test_fusion.py"
Cohesion: 0.26
Nodes (11): rrf(), _chunk(), test_fuse_scores_are_between_zero_and_one(), test_fuse_single_branch_uses_that_branch_only(), test_rerank_failure_keeps_fused_order(), test_rerank_reorders_and_sets_scores(), test_reranker_returns_none_when_model_fails(), test_rrf_item_in_both_lists_beats_single_list_items() (+3 more)

### Community 3 - "run.py"
Cohesion: 0.15
Nodes (12): attach_references(), chunk_spans(), database_url(), load_corpus(), load_questions(), norm(), Question, split_of() (+4 more)

### Community 4 - "test_cases_route.py"
Cohesion: 0.10
Nodes (13): summarize(), api(), FakeDb, FakeResult, test_case_detail_returns_documents(), test_case_id_with_special_characters_reaches_the_handler(), execute(), test_list_cases() (+5 more)

### Community 5 - "Settings"
Cohesion: 0.21
Nodes (12): get_settings(), Settings, test_cors_origins_accepts_comma_separated(), test_cors_origins_accepts_json_list(), test_database_url_uses_psycopg_driver(), test_jwt_algorithm_must_be_an_hmac_algorithm(), test_production_accepts_safe_config(), test_production_rejects_debug() (+4 more)

### Community 6 - "App.tsx"
Cohesion: 0.13
Nodes (18): App(), useAppDispatch(), useAppSelector, ProtectedRoute(), store, Navbar(), closeMenu(), handleLogout() (+10 more)

### Community 7 - "main.py"
Cohesion: 0.08
Nodes (10): health(), ready(), _DownEngine, _FakeConn, _HealthyEngine, no_redis(), test_health_endpoint(), test_openapi_available() (+2 more)

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.08
Nodes (34): devDependencies, eslint@^10.17.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1, globals@^17.15.0, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0 (+26 more)

### Community 9 - "test_a3_retest_fixes.py"
Cohesion: 0.06
Nodes (27): child_environment(), max_output_bytes(), _compose_backend_limit_mb(), _dockerfile_web_concurrency(), _slow_ok(), test_child_environment_holds_only_safe_variables(), test_default_pdf_budget_fits_the_backend_container_limit(), test_env_example_defaults_match_the_code_defaults() (+19 more)

### Community 10 - "test_a3_tester.py"
Cohesion: 0.10
Nodes (9): api(), _bomb_pdf(), _FakeDb, _loop_gaps_during(), _pdf(), _repeated_kids_pdf(), test_malformed_page_tree_is_a_pdf_extraction_error(), test_pdf_bomb_neither_freezes_the_loop_nor_outlives_the_time_box() (+1 more)

### Community 11 - "Upload Route Tests"
Cohesion: 0.10
Nodes (17): test_a_refused_retry_does_not_bump(), test_deleting_a_document_bumps_in_the_same_transaction_before_the_commit(), test_deleting_someone_elses_or_a_missing_document_does_not_bump(), test_retrying_a_failed_document_bumps_before_the_commit(), _doc(), FakeDb, _real_doc(), setup() (+9 more)

### Community 12 - "Dashboard Screenshot"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 13 - "test_upload_route.py"
Cohesion: 0.11
Nodes (14): FakeDb, _pdf(), test_blank_case_id_is_stored_as_no_case(), test_create_document_drops_client_supplied_ingest_key(), test_nul_in_case_id_is_422(), test_save_and_queue_strips_ingest_key_for_every_caller(), test_upload_blank_pdf(), test_upload_non_pdf_content() (+6 more)

### Community 14 - "dependencies"
Cohesion: 0.29
Nodes (7): dependencies, lucide-react@^1.94.0, react@^19.3.1, react-dom@^19.3.1, react-redux@^9.1.0, react-router-dom@^7.18.8, react-dom

### Community 15 - "test_ingest_worker.py"
Cohesion: 0.12
Nodes (28): TransientError, _doc(), Store, test_attempts_already_exhausted_fails_without_embedding(), test_database_error_on_write_is_transient(), test_database_outage_outside_the_write_phase_is_transient(), test_document_deleted_during_processing_ends_cleanly_without_orphans(), test_embedding_failure_marks_failed_with_reason_and_no_chunks() (+20 more)

### Community 16 - "Welcome Hero Panel"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 17 - "PdfExtractionError"
Cohesion: 0.14
Nodes (16): extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, test_route_passes_user_and_disconnect_check(), spy(), _make_pdf(), _scan_pixmap() (+8 more)

### Community 18 - "Documents.tsx"
Cohesion: 0.09
Nodes (22): ExtractionReport, CLASS, StatusBadge(), ACTIVE, onUpload(), STATUS_ORDER, ACTIVE, STATUS_ORDER (+14 more)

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

### Community 31 - "auth.py"
Cohesion: 0.06
Nodes (8): get_current_user(), me(), get_db(), test_nul_in_case_path_is_404_without_a_query(), api(), FakeDb, _row(), test_list_falls_back_on_recursion_error()

### Community 32 - "Eval README"
Cohesion: 0.20
Nodes (10): Caveat: machine-written questions only partly human-checked, CAP corpus (Caselaw Access Project Georgia opinions), Dataset: 13 judgments, 376 chunks, 150 questions, Eval README, Metrics: context_precision, context_recall, hit@5, mrr@10, ndcg@10, Precision ceiling ~0.27, Question types exact/paraphrase/multi_chunk/unanswerable, Relevance: chunk holds >=50% of evidence quote (+2 more)

### Community 33 - "Hybrid retrieval (hybrid_search.py)"
Cohesion: 0.17
Nodes (17): V0 legacy (cosine + ts_rank_cd, frozen legacy.py), V1 dense only, V3 RRF(dense,BM25), V4 RRF + re-rank (shipped), V5 dense + re-rank, Variants V0-V5, Retrieval evaluation summary (test split), Latency: v0 p50 2 ms vs v4 p50 667 ms (+9 more)

### Community 34 - "environment"
Cohesion: 0.26
Nodes (12): environment, APP_ENV, CORS_ORIGINS, DATABASE_URL, DEBUG, EMBEDDING_CACHE_DIR, FORWARDED_ALLOW_IPS, JWT_SECRET_KEY (+4 more)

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
Nodes (52): CC-005 JWT and auth-library hardening, CC-011 PDF upload validation, CC-012 PDF per-page extraction report, CC-013 List, get, delete, retry documents with owner isolation, CC-021 Idempotent ingestion (no duplicate chunks), CC-022 Re-queue stuck documents, CC-023 Consumer failure handling, CC-024 RabbitMQ client behaviour (+44 more)

### Community 39 - "context"
Cohesion: 0.48
Nodes (7): build, context, dockerfile, build, build, build, build

### Community 40 - "Compose Volumes & Redis"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 41 - "test_b1_fixes.py"
Cohesion: 0.07
Nodes (26): RedisDataError, RedisUnavailableError, normalise_question(), _capitalised(), _content(), may_share_answer(), _negations(), _numbers() (+18 more)

### Community 42 - "environment"
Cohesion: 0.08
Nodes (23): depends_on, environment, fake-llm, GEMINI_API_KEY, GEMINI_BASE_URL, LLM_MAX_RETRIES, LLM_REQUESTS_PER_MINUTE, LOGIN_RATE_LIMIT_PER_MINUTE (+15 more)

### Community 43 - "services"
Cohesion: 0.20
Nodes (9): command, container_name, image, services, redis, volumes, postgres_data, x-backend-build (+1 more)

### Community 44 - "postgres"
Cohesion: 0.15
Nodes (13): services, POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports (+5 more)

### Community 45 - "Plan: Case Compass RAG Judicial AI Platform"
Cohesion: 0.29
Nodes (6): Learn Mode (study/flashcards), MediQuery Navigator (medical RAG project spec), User-Scoped RAG for Medical Documents, Plan: Case Compass RAG Judicial AI Platform, Redis Session/Cache Layer (planned), Plan Verification Steps

### Community 46 - "test_query_cache.py"
Cohesion: 0.13
Nodes (42): cosine(), _pack(), axis(), make_response(), test_a_fast_redis_never_trips_the_budget(), test_cosine_alone_is_never_enough_even_when_semantic_matching_is_on(), test_a_full_redis_that_refuses_writes_does_not_serve_the_old_answer(), test_a_semantic_entry_is_not_served_after_its_ttl() (+34 more)

### Community 47 - "Compose Backend Service"
Cohesion: 0.25
Nodes (9): container_name, env_file, image, mem_limit, ports, path, required, backend (+1 more)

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

### Community 52 - "cases.py"
Cohesion: 0.14
Nodes (10): get_case(), list_cases(), _summary_rows(), cache_stats(), system_info(), CacheStats, CaseDetail, CaseSummary (+2 more)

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
Cohesion: 0.13
Nodes (7): _nginx_x_forwarded_for(), test_client_ip_behind_the_shipped_nginx_cannot_be_forged(), app(), call(), _trusted_proxy_and_peer(), test_pdf_reader_is_the_first_process_the_kernel_kills(), _fresh_reader_state()

### Community 58 - "browser_check.js"
Cohesion: 0.08
Nodes (18): { chromium }, [base, email, password, out], { chromium }, fs, log, path, pdf, [base, email, password, out, redisPid] (+10 more)

### Community 66 - "test_rabbitmq.py"
Cohesion: 0.15
Nodes (18): _by_key(), _client(), FakeChannel, FakeMessage, _noop(), test_consume_sets_prefetch_and_declares_queues(), test_malformed_json_goes_to_dlq_and_is_acked(), test_message_is_requeued_if_dead_lettering_itself_fails() (+10 more)

### Community 68 - "test_sweep_stops_the_batch_when_the_database_is_unreachable"
Cohesion: 0.25
Nodes (3): _DownDb, test_sweep_stops_the_batch_when_the_database_is_unreachable(), factory()

### Community 70 - "jobs"
Cohesion: 0.12
Nodes (18): name, runs-on, name, runs-on, env, name, runs-on, timeout-minutes (+10 more)

### Community 74 - "ingest_worker.py"
Cohesion: 0.09
Nodes (21): embed_texts(), _claim(), _Claim, _embed_with_heartbeat(), _fail(), handle_message(), _heartbeat(), InvalidMessageError (+13 more)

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
Cohesion: 0.17
Nodes (20): _b64(), _claims(), _forge(), _get(), test_alg_none_rejected(), test_alg_none_with_non_empty_signature_rejected(), test_baseline_valid_token_is_accepted(), test_expired_token_rejected() (+12 more)

### Community 80 - "test_a1b_tester.py"
Cohesion: 0.10
Nodes (13): failure_state(), ingest_state(), mark_failed_raw(), meta_dict(), parse_attempts(), public_failure_reason(), valid_extraction(), _handle_doc() (+5 more)

### Community 81 - "helpers.tsx"
Cohesion: 0.13
Nodes (23): createStore(), CaseDetail(), denied, renderApp(), user, user, detail(), mount() (+15 more)

### Community 82 - "test_auth_flow.py"
Cohesion: 0.15
Nodes (16): RefreshToken, hash_token(), issue_refresh_token(), revoke_refresh_token(), rotate_refresh_token(), account(), _login_cookies(), _register_login_me() (+8 more)

### Community 83 - "test_hardening.py"
Cohesion: 0.17
Nodes (10): _check_no_store(), test_api_csp_is_locked_down_on_json_responses(), test_auth_responses_are_no_store(), test_cors_preflight_allowed_origin(), test_cors_preflight_disallowed_origin_gets_no_allow_origin(), test_docs_page_is_not_broken_by_csp(), test_error_500_still_carries_security_headers(), test_hsts_only_over_tls_or_production() (+2 more)

### Community 84 - "extract_pdf_text_isolated"
Cohesion: 0.07
Nodes (28): extract_pdf_text_isolated(), test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader(), scenario(), hog(), victim(), test_oversized_child_output_is_cut_off(), test_reader_child_does_not_get_the_api_secrets(), test_waiting_for_a_reader_slot_is_bounded() (+20 more)

### Community 85 - "Rules"
Cohesion: 0.12
Nodes (15): 1. Answer first, 2. Kill ceremony, 3. Short word, 4. Articles optional, meaning never, 5. One idea per sentence, 6. Payload verbatim, 7. Tool runs: bounded status, 8. User's language (+7 more)

### Community 86 - "test_a1c_retest_db.py"
Cohesion: 0.19
Nodes (19): _auth(), _insert(), test_deeply_nested_metadata_does_not_break_the_list(), test_fallback_keeps_a_valid_extraction_report(), test_retry_of_an_undecodable_failed_row_is_not_a_500(), _add_chunks(), _deep(), _row() (+11 more)

### Community 87 - "search.py"
Cohesion: 0.09
Nodes (17): _enforce_search_limits(), _retry_headers(), search(), _served(), _all_finite(), _depth(), ExtractionReport, SearchHit (+9 more)

### Community 88 - "test_a3d_proxy_and_pdf_fairness.py"
Cohesion: 0.10
Nodes (22): _attack(), _client_seen_by_uvicorn(), app(), call(), _fresh_reader_state(), _settings(), test_express_lane_stops_a_slow_parse_and_asks_the_user_to_retry(), scenario() (+14 more)

### Community 89 - "themeSlice.ts"
Cohesion: 0.23
Nodes (10): handleTheme(), MODES, initialTheme(), isMode(), readSavedTheme(), saveTheme(), THEME_STORAGE_KEY, ThemeMode (+2 more)

### Community 90 - "build_messages"
Cohesion: 0.21
Nodes (8): build_messages(), _escape_passage(), test_delimiters_inside_passage_are_neutralised(), test_passages_are_fenced_in_user_message_and_query_follows(), test_passages_are_numbered_individually(), test_system_prompt_does_not_contain_passages(), test_system_prompt_marks_passages_untrusted_and_keeps_grounding(), CC-042 Prompt-injection hardening of the answer prompt

### Community 91 - "Rules"
Cohesion: 0.15
Nodes (12): 1. Fragments, 2. One word when one word is enough, 3. Each fact once, 4. Cut conjunctions only when order survives, 5. Tool runs, 6. Never perform, Floor, Persistence (+4 more)

### Community 92 - "test_documents_create.py"
Cohesion: 0.08
Nodes (27): test_creating_a_document_bumps_in_the_same_transaction_before_the_commit(), api(), _body(), FakeDb, _health_latency_during(), _pdf(), test_case_id_max_128_on_every_route(), test_create_broker_outage_still_201() (+19 more)

### Community 93 - "_get_model"
Cohesion: 0.18
Nodes (4): _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder

### Community 94 - "chunk_text"
Cohesion: 0.29
Nodes (4): chunk_text(), test_chunk_empty_input_returns_empty(), test_chunk_long_text_splits_into_multiple(), test_chunk_short_text_returns_single_chunk()

### Community 95 - "test_cases_db.py"
Cohesion: 0.31
Nodes (5): _add(), _signed_in(), test_counts_and_isolation(), test_odd_case_ids_round_trip(), two_users()

### Community 97 - "Case Compass requirements and tickets"
Cohesion: 0.22
Nodes (8): Binding decisions from the owner, Case Compass requirements and tickets, Open questions for the user, Owner answers and decisions (recorded), Proposals needing user approval, Status key, Summary, Verification runs (2026-12-20, this worktree)

### Community 98 - "hybrid_search.py"
Cohesion: 0.24
Nodes (8): apply_rerank(), fuse(), hybrid_search(), retrieve_candidates(), RetrievedChunk, get_variant(), search(), CC-032 Cross-encoder re-ranker with fallback

### Community 99 - "test_b2_tester_db.py"
Cohesion: 0.16
Nodes (6): test_blank_and_case_ids_stay_isolated_between_users(), _add(), _signed_in(), test_hostile_case_ids_are_isolated_and_never_500(), test_stored_blank_case_ids_are_not_cases(), two_users()

### Community 100 - "documents.py"
Cohesion: 0.12
Nodes (20): _check_quota(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _persist(), _queue() (+12 more)

### Community 101 - "asyncio"
Cohesion: 0.15
Nodes (11): cmd(), express_turns(), many(), main(), sample(), handle(), main(), pipe() (+3 more)

### Community 102 - "e2e/package.json"
Cohesion: 0.17
Nodes (9): description, devDependencies, @playwright/test@1.49.1, name, private, scripts, test, version (+1 more)

### Community 103 - "logging.py"
Cohesion: 0.33
Nodes (3): redact_url(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

### Community 104 - "Okapi BM25 in SQL"
Cohesion: 0.40
Nodes (6): V2 BM25 only, Hybrid retrieval build: dense 50 + BM25 50 -> RRF k=60 -> rerank 30 -> 5, Migration 0003_bm25_columns.py, Okapi BM25 in SQL, Data model: users, documents, document_chunks, Alembic migrations 0001 initial, 0002 HNSW, 0003 BM25 columns

### Community 105 - "SlidingWindowLimiter"
Cohesion: 0.07
Nodes (41): SlidingWindowLimiter, test_a_poisoned_key_does_not_switch_shared_rate_limits_off(), test_two_limiter_instances_share_one_real_redis(), fake_client(), gate_with(), counting(), test_a_poisoned_key_does_not_switch_shared_rate_limits_off(), test_every_key_the_cache_writes_has_a_ttl() (+33 more)

### Community 106 - "with"
Cohesion: 0.15
Nodes (13): with, cache, cache-dependency-path, cache-from, cache-to, context, enable-cache, if-no-files-found (+5 more)

### Community 108 - "test_pip_audit_gate.py"
Cohesion: 0.24
Nodes (5): test_expired_waiver_fails_again(), test_report_missing_the_app_dependencies_is_flagged(), test_waived_finding_passes(), test_waiver_for_other_id_does_not_cover_new_advisory(), _waiver()

### Community 109 - "types"
Cohesion: 0.17
Nodes (4): RecordingClient, run(), _run(), test_hostile_text_only_inside_single_fenced_block()

### Community 110 - ".connect_with_retry"
Cohesion: 0.15
Nodes (9): FakeConnection, _flaky_connect(), fake_connect_robust(), test_connect_is_idempotent(), fake_connect_robust(), test_connect_with_retry_does_not_swallow_other_errors(), test_connect_with_retry_gives_up_after_the_timeout(), test_connect_with_retry_timeout_zero_is_a_single_attempt() (+1 more)

### Community 111 - "test_a3_fixes.py"
Cohesion: 0.06
Nodes (28): has_nul(), limit_error(), reject_nul(), reject_nul_deep(), clean_case_id(), DocumentCreate, SearchRequest, normalise_email() (+20 more)

### Community 112 - "create_access_token"
Cohesion: 0.19
Nodes (15): create_access_token(), decode_access_token(), test_bearer_header_still_works_without_origin(), test_bearer_write_ignores_csrf(), test_cookie_alone_authenticates_a_read(), test_inactive_user_is_rejected(), test_default_access_token_lifetime_is_15_minutes(), test_each_token_has_a_unique_jti() (+7 more)

### Community 113 - "_HeartbeatTimer"
Cohesion: 0.20
Nodes (5): _HeartbeatTimer, _max_processing_seconds(), test_huge_processing_max_seconds_does_not_crash_the_timer(), test_processing_max_seconds_zero_means_three_times_the_timeout(), test_processing_deadline_defaults_to_three_times_the_timeout_and_is_configurable()

### Community 116 - "QueryCache"
Cohesion: 0.08
Nodes (16): key_prefix(), CacheContext, _digest(), Lookup, QueryCache, write(), settings_fingerprint(), test_a_slow_redis_spends_the_budget_then_the_cache_is_skipped_and_the_breaker_opens() (+8 more)

### Community 119 - "theme-contrast.test.ts"
Cohesion: 0.18
Nodes (8): css, dark, light, lum(), over(), parse(), ratio(), RGB

### Community 120 - "frontend"
Cohesion: 0.14
Nodes (14): condition, subnet, ipam, ipv4_address, backend, container_name, depends_on, mem_limit (+6 more)

### Community 121 - "sweep_once"
Cohesion: 0.12
Nodes (15): sweep_once(), api(), fake_models(), make_doc(), _row(), session_factory(), _sweep_concurrently(), publish() (+7 more)

### Community 122 - "config.py"
Cohesion: 0.08
Nodes (5): CachedAnswer, _Entry, _SemanticEntry, _no_real_redis(), resp()

### Community 123 - "fair.py"
Cohesion: 0.22
Nodes (12): client(), main(), make_account(), monitor(), readers(), scenario(), hog(), victim() (+4 more)

### Community 124 - "worker"
Cohesion: 0.33
Nodes (6): worker, command, container_name, image, mem_limit, restart

### Community 125 - "datetime"
Cohesion: 0.15
Nodes (13): setup_logging(), _load_stuck(), _main(), _stuck_filter(), _stuck_ids(), select_and_update(), _sweep_one(), test_a_hung_embedding_call_is_eventually_treated_as_stuck() (+5 more)

### Community 126 - "_has_unfinished_documents"
Cohesion: 0.22
Nodes (3): _has_unfinished_documents(), test_a_failing_unfinished_check_means_do_not_cache(), test_the_unfinished_check_is_scoped_to_the_case_of_the_search()

### Community 127 - "json"
Cohesion: 0.08
Nodes (13): _unpack(), check(), norm(), evaluate(), load_waivers(), main(), missing_required(), app() (+5 more)

### Community 128 - "RedisGate"
Cohesion: 0.07
Nodes (10): _describe(), RedisGate, TooSlowError, _Conn, _Engine, test_blank_url_counts_as_not_configured(), test_client_is_built_with_short_timeouts_no_retries_and_the_password(), test_no_url_means_disabled_and_every_call_raises() (+2 more)

### Community 129 - "Follow-up defects raised by testers"
Cohesion: 0.08
Nodes (11): test_memory_budget_counts_every_process_in_the_backend_container(), test_a_slow_redis_cannot_add_more_than_the_budget_to_a_search(), test_the_guard_refuses_pairs_that_differ_only_in_a_stop_word_or_a_symbol(), api(), _FlakyOnce, _NoEvictionFull, _Pipeline, test_a_delete_after_one_redis_timeout_still_invalidates() (+3 more)

### Community 130 - "FakeDB"
Cohesion: 0.14
Nodes (4): env(), FakeDB, FakeResult, user()

### Community 131 - "pdf_isolation.py"
Cohesion: 0.07
Nodes (23): _acquire_slot(), _cancel(), _charge(), _discard(), _dispatch(), _empty_work_dir(), _express_slots(), _feed() (+15 more)

### Community 132 - "pdf_worker.py"
Cohesion: 0.18
Nodes (8): apply_limits(), main(), prefer_as_oom_victim(), run(), run_as_process(), test_apply_limits_zero_is_a_noop(), test_worker_memory_error_is_a_plain_error(), test_worker_run_and_main_protocol()

### Community 133 - "genpdf.py"
Cohesion: 0.39
Nodes (3): bomb(), image_pdf(), text_pdf()

### Community 135 - "echo_llm.py"
Cohesion: 0.12
Nodes (3): Handler, Echo, Handler

### Community 136 - "PdfReaderBusyError"
Cohesion: 0.15
Nodes (6): _admit(), _ExpressTimeoutError, PdfClientGoneError, PdfReaderBusyError, test_route_answers_busy_with_retry_after(), busy()

### Community 137 - "security.py"
Cohesion: 0.33
Nodes (5): hash_password(), _pw_bytes(), verify_password(), test_long_password_is_handled_like_before(), test_password_hash_verifies()

### Community 138 - "test_search_cache_route.py"
Cohesion: 0.09
Nodes (29): unit_vec(), api(), Pipeline, _post(), _semantic_on(), test_a_hit_does_not_use_the_llm_limiter_but_does_use_the_user_limit(), test_a_hit_is_shown_under_the_question_as_asked(), test_a_question_below_the_threshold_is_a_miss_and_reuses_its_embedding() (+21 more)

### Community 140 - "Retest evidence: ticket A3d (defects T-A3-11, T-A3-12, T-A3-13)"
Cohesion: 0.29
Nodes (6): Automated runs (local, Python 3.11, Postgres 16 + pgvector), Files, Gate, Not tested, Retest evidence: ticket A3d (defects T-A3-11, T-A3-12, T-A3-13), Setup

### Community 141 - "time"
Cohesion: 0.14
Nodes (8): alembic(), migrate(), q(), paste(), search(), upload(), user(), wait_ready()

### Community 142 - "measure_slow_redis.py"
Cohesion: 0.11
Nodes (12): boot_ci(), load(), main(), stat(), cosine(), main(), summary(), timed() (+4 more)

### Community 144 - "B2 independent tester evidence (Dashboard, Case detail, Settings and theme)"
Cohesion: 0.40
Nodes (4): B2 independent tester evidence (Dashboard, Case detail, Settings and theme), Files, Results, Setup of the browser run

### Community 145 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

### Community 146 - "test_a3_tester_db.py"
Cohesion: 0.13
Nodes (6): tc(), test_nul_in_create_fields_is_not_500(), test_nul_in_search_and_login_and_upload_form_is_not_500(), test_parallel_uploads_at_last_slot_store_only_one(), test_submitted_text_never_reaches_the_log(), _user()

### Community 148 - "uuid"
Cohesion: 0.10
Nodes (9): _reference_bm25(), _seed(), test_bm25_ranking_matches_reference_and_ignores_other_users(), test_case_filter_scopes_both_branches(), test_keyword_only_hit_survives_fusion(), test_long_question_matches_with_any_term(), _vec(), user() (+1 more)

### Community 149 - "B2 independent retest evidence (fixes for T-B2-1..5)"
Cohesion: 0.50
Nodes (3): B2 independent retest evidence (fixes for T-B2-1..5), Results, Setup

### Community 152 - "test_redis_cache_db.py"
Cohesion: 0.10
Nodes (10): _me(), test_another_users_version_is_untouched(), test_documents_still_ingesting_block_caching_until_the_worker_finishes(), test_entries_have_a_ttl_and_keys_hold_no_question_text(), test_every_key_the_cache_and_the_limiters_write_has_a_ttl(), test_llm_error_is_not_cached(), boom(), test_migration_0006_adds_the_column_and_roundtrips() (+2 more)

### Community 153 - "make_hit"
Cohesion: 0.11
Nodes (10): make_hit(), Counting, call(), _Pipe, test_a_delete_while_the_breaker_is_open_never_serves_the_deleted_answer(), test_a_hit_costs_one_cache_round_trip_on_the_critical_path(), test_the_search_route_serves_normally_while_redis_is_slow_then_bypasses(), slow_stack() (+2 more)

### Community 154 - "login"
Cohesion: 0.16
Nodes (10): _clear_auth_cookies(), _client_ip(), login(), logout(), refresh(), register(), _set_auth_cookies(), _too_many() (+2 more)

### Community 155 - "pytest"
Cohesion: 0.26
Nodes (13): _normalise(), verify_csrf(), _request(), test_allowed_origin_passes(), test_foreign_origin_rejected(), test_foreign_referer_rejected(), test_missing_origin_and_referer_rejected(), test_origin_null_rejected() (+5 more)

### Community 159 - "FakeSession"
Cohesion: 0.11
Nodes (7): worker(), run(), env(), run(), FakeSession, get(), test_unknown_document_is_skipped_without_raising()

### Community 160 - "create_app"
Cohesion: 0.14
Nodes (6): create_app(), lifespan(), app(), client(), _race_two_retries(), go()

### Community 161 - "test_b1_retest_db.py"
Cohesion: 0.16
Nodes (6): Outage, test_a_document_change_during_redis_trouble_is_seen_afterwards(), test_poisoned_values_are_a_miss_and_keep_the_breaker_closed(), plant(), test_two_users_with_the_same_version_and_question_never_share_an_entry(), _uid()

### Community 162 - "test_a1b_retest.py"
Cohesion: 0.17
Nodes (10): api(), _post(), test_deadline_shorter_than_the_beat_interval_sends_no_beat(), test_deeply_nested_metadata_is_rejected_not_500(), test_huge_integer_in_metadata_is_rejected_not_500(), test_invalid_json_is_422_without_echo(), test_missing_field_and_wrong_type_report_every_error(), test_nested_non_finite_metadata_is_422() (+2 more)

### Community 163 - "test_cache_invalidation_hooks.py"
Cohesion: 0.12
Nodes (9): events(), me(), test_a_document_deleted_during_processing_does_not_bump(), test_a_failed_commit_loses_the_bump_together_with_the_chunks(), test_a_failed_ingestion_does_not_bump(), test_a_skipped_document_does_not_bump(), test_finishing_ingestion_bumps_once_in_the_transaction_that_makes_it_searchable(), test_ingestion_never_touches_redis() (+1 more)

### Community 164 - "LLMUnavailableError"
Cohesion: 0.14
Nodes (11): LLMUnavailableError, test_llm_failure_returns_friendly_error(), _fail(), CC-041 LLM call resilience, B1 independent tester: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed), Browser walkthrough (Playwright, 1280 x 900), Findings by file, Latency (median / p95 in ms, 8 questions each, HTTP round trip on loopback; `latency.jsonl`) (+3 more)

### Community 165 - "_Db"
Cohesion: 0.13
Nodes (4): boom_client(), _Db, reg(), _Result

### Community 166 - "security_headers"
Cohesion: 0.18
Nodes (5): unhandled_exception_handler(), security_headers(), SecurityHeadersMiddleware, send_with_headers(), CC-053 Error handler, CORS and security headers

### Community 167 - "test_a1b_retest_db.py"
Cohesion: 0.23
Nodes (8): client(), _exists(), _new_user(), session_factory(), test_fallback_read_is_owner_only_for_list_get_and_delete(), test_fallback_read_treats_stored_values_as_data(), users(), _make()

### Community 168 - "test_b2_retest_db.py"
Cohesion: 0.22
Nodes (5): no_publish(), origin(), test_invisible_only_case_id_is_no_case(), test_nul_in_other_text_fields_is_not_a_500(), test_stored_unicode_blank_case_ids_are_not_cases()

### Community 169 - "_free_port"
Cohesion: 0.20
Nodes (5): noeviction_redis(), _free_port(), test_a_full_noeviction_redis_never_serves_a_deleted_or_missing_document(), test_redis_killed_mid_run_still_serves_searches(), test_redis_unreachable_search_and_ready_still_work()

### Community 170 - "BlockingLlm"
Cohesion: 0.28
Nodes (3): BlockingLlm, test_a_document_ingested_while_a_search_runs_is_found_by_the_next_search(), Llm

### Community 171 - "env"
Cohesion: 0.22
Nodes (4): _embed(), env(), add_document(), redis_url()

### Community 172 - "test_embeddings.py"
Cohesion: 0.22
Nodes (4): _clear_cache(), _FakeEmbedder, test_hf_backend_requires_token(), test_local_backend_is_default()

### Community 173 - "test_hung_embedding_is_recovered_by_the_sweeper_and_can_be_retried"
Cohesion: 0.25
Nodes (5): test_deeply_nested_pending_row_is_failed_not_left_pending(), publish(), test_hung_embedding_is_recovered_by_the_sweeper_and_can_be_retried(), hung_embed(), test_sweep_aborted_by_a_db_outage_processes_the_rest_next_time()

### Community 174 - "_search_in_thread"
Cohesion: 0.25
Nodes (3): _search_in_thread(), test_a_delete_that_commits_between_the_version_read_and_retrieval_is_not_stale(), test_a_search_in_flight_during_a_delete_never_leaves_the_deleted_text_in_the_cache()

### Community 175 - "scripts"
Cohesion: 0.25
Nodes (8): scripts, build, dev, lint, preview, test, test:coverage, typecheck

### Community 176 - "test_redis_config.py"
Cohesion: 0.43
Nodes (4): _fresh(), test_defaults_redis_off_and_exact_only_cache_policy(), test_out_of_range_values_are_refused_at_startup(), test_values_come_from_the_environment()

### Community 177 - "Ordered build plan"
Cohesion: 0.29
Nodes (7): Batch 0 - hygiene (serial, small, do first), Batch A - independent, run in parallel, Batch B - after Batch A merged, Batch C - after A1, A3 merged, Batch D - integration, serial, last, Batch E - blocked on the Gemini key, Ordered build plan

### Community 178 - "B1 retest: query cache and shared limits (T-B1-1 to T-B1-9)"
Cohesion: 0.29
Nodes (6): B1 retest: query cache and shared limits (T-B1-1 to T-B1-9), Files, Not tested, Setup, Suites (branch with the retest's tests), Verdicts

### Community 179 - "test_env_example.py"
Cohesion: 0.47
Nodes (3): _listed_vars(), test_every_env_example_variable_is_a_setting(), test_every_setting_is_documented_in_env_example()

### Community 182 - "CC-061 Query cache"
Cohesion: 0.40
Nodes (4): test_a_delete_while_the_breaker_is_open_never_serves_the_deleted_text(), test_another_user_never_gets_a_hit_and_never_sees_the_text(), test_delete_invalidates_and_deleted_text_is_gone(), CC-061 Query cache

### Community 183 - "cache"
Cohesion: 0.40
Nodes (3): cache(), rc(), _semantic_matching_on()

### Community 184 - "migrate"
Cohesion: 0.40
Nodes (5): command, container_name, image, restart, migrate

### Community 185 - "physical_check.sh"
Cohesion: 0.70
Nodes (4): ready(), search(), physical_check.sh script, wait_ready_docs()

### Community 186 - "B1 evidence: Redis (CC-060, CC-061, CC-063; CC-062 and CC-092 closed as Won't do)"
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
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1283 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **41 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `extract_pdf_text_isolated()` connect `extract_pdf_text_isolated` to `pdf_isolation.py`, `documents.py`, `PdfReaderBusyError`, `test_a3_retest_fixes.py`, `PdfExtractionError`, `test_a3d_proxy_and_pdf_fairness.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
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
- **Should `sqlalchemy` be split into smaller, more focused modules?**
  _Cohesion score 0.08244897959183674 - nodes in this community are weakly interconnected._
- **Why does `User` connect `documents.py` to `sqlalchemy`, `test_b1_retest_db.py`, `test_b2_tester_db.py`, `env`, `test_auth_flow.py`, `test_a3_tester_db.py`, `cases.py`, `search.py`, `test_redis_cache_db.py`, `login`, `test_cases_db.py`, `auth.py`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Should `test_rag_llm.py` be split into smaller, more focused modules?**
  _Cohesion score 0.13 - nodes in this community are weakly interconnected._
- **Why does `Follow-up defects raised by testers` connect `Follow-up defects raised by testers` to `RedisGate`, `pdf_isolation.py`, `main.py`, `test_a3_retest_fixes.py`, `PdfExtractionError`, `test_redis_cache_db.py`, `auth.py`, `test_b2_retest_db.py`, `test_b1_fixes.py`, `_free_port`, `test_query_cache.py`, `CC-061 Query cache`, `test_a3_retest2.py`, `ingest_worker.py`, `test_requeue.py`, `test_a1b_tester.py`, `extract_pdf_text_isolated`, `test_a1c_retest_db.py`, `test_a3d_proxy_and_pdf_fairness.py`, `Case Compass requirements and tickets`, `documents.py`, `SlidingWindowLimiter`, `test_pip_audit_gate.py`, `test_a3_fixes.py`, `QueryCache`, `datetime`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `COVID-19 Force Majeure Possession Delay` and `Meera Raghavan v. Coastline Builders`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._