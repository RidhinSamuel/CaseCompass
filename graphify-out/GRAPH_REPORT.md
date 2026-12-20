# Graph Report - agent-a14576a42b08fffab  (2026-12-20)

## Corpus Check
- 217 files · ~176,618 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 31 file(s) not represented in the graph (top: .jsonl 16, (none) 8, .conf 2)

## Summary
- 2608 nodes · 5340 edges · 155 communities (121 shown, 34 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 254 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `e69548c3`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Document
- test_rag_llm.py
- test_fusion.py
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
- store.ts
- test_ingest_worker.py
- Welcome Hero Panel
- extract_pdf_text
- Documents.tsx
- Upload Case File Form
- User Isolation Screenshot
- rabbitmq.py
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
- test_a3_fixes.py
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
- case.py
- backend-fast
- backend-functional
- CI Env Vars
- Favicon Branding
- test_a3_retest2.py
- render.js
- Vite Env Types
- API Package
- Core Package
- FakeChannel
- test_a1b_tester.py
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
- rag.py
- test_a3d_proxy_and_pdf_fairness.py
- themeSlice.ts
- build_messages
- Rules
- test_documents_create.py
- embeddings.py
- chunk_text
- uuid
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
- test_rabbitmq.py
- schemas/document.py
- create_access_token
- _HeartbeatTimer
- browser-1/README.md
- cloud-setup.sh
- theme-contrast.test.ts
- frontend
- test_a1b_tester_db.py
- test_documents_api_db.py
- fair.py
- worker
- _stuck_ids
- math
- json
- test_undecodable_rows.py
- Follow-up defects raised by testers
- FakeDB
- pdf_isolation.py
- pdf_worker.py
- sys
- _FakeDb
- header_echo.py
- PdfReaderBusyError
- security.py
- sqlalchemy
- A3/README.md
- Retest evidence: ticket A3d (defects T-A3-11, T-A3-12, T-A3-13)
- test_login_works_for_account_stored_with_capitals
- report.py
- A3-retest/README.md
- B2 independent tester evidence (Dashboard, Case detail, Settings and theme)
- on
- test_a3_tester_db.py
- _FakeDB
- test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader
- B2 independent retest evidence (fixes for T-B2-1..5)
- mut.sh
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
2. `extract_pdf_text_isolated()` - 42 edges
3. `sweep_once()` - 35 edges
4. `create_access_token()` - 33 edges
5. `Follow-up defects raised by testers` - 32 edges
6. `Settings` - 30 edges
7. `Document` - 29 edges
8. `PdfExtractionError` - 29 edges
9. `Store` - 28 edges
10. `get_current_user()` - 28 edges

## Surprising Connections (you probably didn't know these)
- `CC-022 Re-queue stuck documents` --references--> `_queue()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `CC-013 List, get, delete, retry documents with owner isolation` --references--> `_get_owned()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/routes/documents.py
- `Verification runs (2026-12-20, this worktree)` --references--> `test_register_login_me()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_auth_flow.py
- `CC-062 Sessions` --references--> `get_current_user()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/deps.py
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

## Communities (155 total, 34 thin omitted)

### Community 0 - "Document"
Cohesion: 0.16
Nodes (6): Base, TimestampMixin, DocumentChunk, Document, User, main()

### Community 1 - "test_rag_llm.py"
Cohesion: 0.15
Nodes (15): _generate(), _get_client(), FakeClient, _reply(), _status_error(), test_bad_request_maps_to_502(), test_client_uses_configured_timeout_and_retries(), test_missing_api_key_is_reported_not_crashed() (+7 more)

### Community 2 - "test_fusion.py"
Cohesion: 0.15
Nodes (13): rrf(), _model(), rerank(), _chunk(), test_fuse_scores_are_between_zero_and_one(), test_fuse_single_branch_uses_that_branch_only(), test_rerank_failure_keeps_fused_order(), test_rerank_reorders_and_sets_scores() (+5 more)

### Community 3 - "run.py"
Cohesion: 0.13
Nodes (13): attach_references(), chunk_spans(), database_url(), load_corpus(), load_questions(), norm(), Question, split_of() (+5 more)

### Community 4 - "test_cases_route.py"
Cohesion: 0.08
Nodes (16): get_case(), list_cases(), summarize(), _summary_rows(), api(), FakeDb, FakeResult, test_case_detail_returns_documents() (+8 more)

### Community 5 - "pytest"
Cohesion: 0.06
Nodes (37): get_settings(), Settings, _normalise(), verify_csrf(), test_empty_case_id_is_not_a_case(), api(), _post(), test_deadline_shorter_than_the_beat_interval_sends_no_beat() (+29 more)

### Community 6 - "App.tsx"
Cohesion: 0.14
Nodes (15): apiSlice, App(), useAppDispatch(), useAppSelector, ProtectedRoute(), Navbar(), closeMenu(), handleLogout() (+7 more)

### Community 7 - "test_health.py"
Cohesion: 0.12
Nodes (9): health(), ready(), _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint() (+1 more)

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.05
Nodes (46): devDependencies, eslint@^10.17.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1, globals@^17.15.0, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0 (+38 more)

### Community 9 - "test_a3_retest_fixes.py"
Cohesion: 0.07
Nodes (24): max_output_bytes(), _compose_backend_limit_mb(), _dockerfile_web_concurrency(), _slow_ok(), test_default_pdf_budget_fits_the_backend_container_limit(), test_env_example_defaults_match_the_code_defaults(), test_hang_up_kills_the_running_reader(), gone() (+16 more)

### Community 10 - "test_a3_tester.py"
Cohesion: 0.10
Nodes (9): api(), _bomb_pdf(), _FakeDb, _loop_gaps_during(), _pdf(), _repeated_kids_pdf(), test_malformed_page_tree_is_a_pdf_extraction_error(), test_pdf_bomb_neither_freezes_the_loop_nor_outlives_the_time_box() (+1 more)

### Community 11 - "Upload Route Tests"
Cohesion: 0.12
Nodes (13): _doc(), FakeDb, _real_doc(), setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_failed_document_returns_short_fixed_reason_not_internals() (+5 more)

### Community 12 - "Dashboard Screenshot"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 13 - "test_upload_route.py"
Cohesion: 0.12
Nodes (14): FakeDb, _pdf(), test_blank_case_id_is_stored_as_no_case(), test_create_document_drops_client_supplied_ingest_key(), test_nul_in_case_id_is_422(), test_save_and_queue_strips_ingest_key_for_every_caller(), test_upload_blank_pdf(), test_upload_non_pdf_content() (+6 more)

### Community 14 - "store.ts"
Cohesion: 0.15
Nodes (14): dependencies, lucide-react@^1.94.0, react-dom@^19.3.1, react-redux@^9.1.0, react-router-dom@^7.18.8, @reduxjs/toolkit@^2.2.0, AppDispatch, AppStore (+6 more)

### Community 15 - "test_ingest_worker.py"
Cohesion: 0.08
Nodes (32): _doc(), env(), run(), FakeSession, Store, test_attempts_already_exhausted_fails_without_embedding(), test_database_error_on_write_is_transient(), test_database_outage_outside_the_write_phase_is_transient() (+24 more)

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

### Community 21 - "rabbitmq.py"
Cohesion: 0.12
Nodes (5): _attempt_of(), _message(), RabbitMQClient, retry_delay_seconds(), test_backoff_is_capped()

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

### Community 31 - "config.py"
Cohesion: 0.10
Nodes (4): get_current_user(), setup_logging(), get_db(), lifespan()

### Community 32 - "Eval README"
Cohesion: 0.20
Nodes (10): Caveat: machine-written questions only partly human-checked, CAP corpus (Caselaw Access Project Georgia opinions), Dataset: 13 judgments, 376 chunks, 150 questions, Eval README, Metrics: context_precision, context_recall, hit@5, mrr@10, ndcg@10, Precision ceiling ~0.27, Question types exact/paraphrase/multi_chunk/unanswerable, Relevance: chunk holds >=50% of evidence quote (+2 more)

### Community 33 - "Hybrid retrieval (hybrid_search.py)"
Cohesion: 0.17
Nodes (17): V0 legacy (cosine + ts_rank_cd, frozen legacy.py), V1 dense only, V3 RRF(dense,BM25), V4 RRF + re-rank (shipped), V5 dense + re-rank, Variants V0-V5, Retrieval evaluation summary (test split), Latency: v0 p50 2 ms vs v4 p50 667 ms (+9 more)

### Community 34 - "environment"
Cohesion: 0.27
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
Nodes (55): CC-005 JWT and auth-library hardening, CC-011 PDF upload validation, CC-012 PDF per-page extraction report, CC-013 List, get, delete, retry documents with owner isolation, CC-021 Idempotent ingestion (no duplicate chunks), CC-022 Re-queue stuck documents, CC-023 Consumer failure handling, CC-024 RabbitMQ client behaviour (+47 more)

### Community 39 - "context"
Cohesion: 0.33
Nodes (9): build, context, dockerfile, build, build, build, x-backend-build, build (+1 more)

### Community 40 - "Compose Volumes & Redis"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 41 - "test_a3_fixes.py"
Cohesion: 0.10
Nodes (14): has_nul(), normalise_email(), Token, UserCreate, UserLogin, UserRead, _pdf_bytes(), test_document_create_rejects_nul() (+6 more)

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

### Community 52 - "case.py"
Cohesion: 0.24
Nodes (5): system_info(), CaseDetail, CaseSummary, SystemInfo, DocumentRead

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
Nodes (10): check(), norm(), _nginx_x_forwarded_for(), test_client_ip_behind_the_shipped_nginx_cannot_be_forged(), app(), call(), _trusted_proxy_and_peer(), _listed_vars() (+2 more)

### Community 66 - "FakeChannel"
Cohesion: 0.12
Nodes (19): TransientError, _by_key(), _client(), FakeChannel, FakeMessage, _noop(), test_consume_sets_prefetch_and_declares_queues(), test_malformed_json_goes_to_dlq_and_is_acked() (+11 more)

### Community 68 - "test_a1b_tester.py"
Cohesion: 0.14
Nodes (8): api(), _DownDb, test_create_document_rejects_non_finite_metadata_numbers(), test_failure_reason_is_always_one_of_the_fixed_sentences(), test_failure_reason_survives_unhashable_code(), test_parse_attempts_odd_json_types(), test_sweep_stops_the_batch_when_the_database_is_unreachable(), factory()

### Community 70 - "jobs"
Cohesion: 0.12
Nodes (18): name, runs-on, name, runs-on, env, name, runs-on, timeout-minutes (+10 more)

### Community 74 - "ingest_worker.py"
Cohesion: 0.10
Nodes (18): _claim(), _Claim, _embed_with_heartbeat(), _fail(), handle_message(), _heartbeat(), InvalidMessageError, main() (+10 more)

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

### Community 80 - "sweep_once"
Cohesion: 0.15
Nodes (11): failure_state(), ingest_state(), mark_failed_raw(), meta_dict(), parse_attempts(), public_failure_reason(), _main(), sweep_once() (+3 more)

### Community 81 - "helpers.tsx"
Cohesion: 0.13
Nodes (23): createStore(), CaseDetail(), Login(), handleSubmit(), denied, renderApp(), user, detail() (+15 more)

### Community 82 - "test_auth_flow.py"
Cohesion: 0.15
Nodes (14): RefreshToken, hash_token(), issue_refresh_token(), revoke_refresh_token(), rotate_refresh_token(), _login_cookies(), _register_login_me(), test_cookie_session_refresh_rotation_and_logout() (+6 more)

### Community 83 - "test_hardening.py"
Cohesion: 0.09
Nodes (14): boom_client(), _check_no_store(), _Db, reg(), _Result, test_api_csp_is_locked_down_on_json_responses(), test_auth_responses_are_no_store(), test_cors_preflight_allowed_origin() (+6 more)

### Community 84 - "extract_pdf_text_isolated"
Cohesion: 0.12
Nodes (20): PdfExtractionError, extract_pdf_text_isolated(), test_oversized_child_output_is_cut_off(), scenario(), hog(), victim(), scenario(), churn_express() (+12 more)

### Community 85 - "Rules"
Cohesion: 0.12
Nodes (15): 1. Answer first, 2. Kill ceremony, 3. Short word, 4. Articles optional, meaning never, 5. One idea per sentence, 6. Payload verbatim, 7. Tool runs: bounded status, 8. User's language (+7 more)

### Community 86 - "test_a1c_retest_db.py"
Cohesion: 0.06
Nodes (40): create_app(), unhandled_exception_handler(), security_headers(), SecurityHeadersMiddleware, send_with_headers(), _auth(), client(), _exists() (+32 more)

### Community 87 - "rag.py"
Cohesion: 0.12
Nodes (13): SearchHit, SearchResponse, answer_question(), LLMUnavailableError, _retry_after(), _ok(), setup(), test_llm_failure_returns_friendly_error() (+5 more)

### Community 88 - "test_a3d_proxy_and_pdf_fairness.py"
Cohesion: 0.06
Nodes (32): _clear_auth_cookies(), _client_ip(), login(), logout(), me(), refresh(), register(), _set_auth_cookies() (+24 more)

### Community 89 - "themeSlice.ts"
Cohesion: 0.19
Nodes (14): handleTheme(), MODES, ThemeToggle(), choose(), onKeyDown(), option(), initialTheme(), isMode() (+6 more)

### Community 90 - "build_messages"
Cohesion: 0.21
Nodes (8): build_messages(), _escape_passage(), test_delimiters_inside_passage_are_neutralised(), test_passages_are_fenced_in_user_message_and_query_follows(), test_passages_are_numbered_individually(), test_system_prompt_does_not_contain_passages(), test_system_prompt_marks_passages_untrusted_and_keeps_grounding(), CC-042 Prompt-injection hardening of the answer prompt

### Community 91 - "Rules"
Cohesion: 0.15
Nodes (12): 1. Fragments, 2. One word when one word is enough, 3. Each fact once, 4. Cut conjunctions only when order survives, 5. Tool runs, 6. Never perform, Floor, Persistence (+4 more)

### Community 92 - "test_documents_create.py"
Cohesion: 0.08
Nodes (26): api(), _body(), FakeDb, _health_latency_during(), _pdf(), test_case_id_max_128_on_every_route(), test_create_broker_outage_still_201(), test_create_does_not_block_event_loop() (+18 more)

### Community 93 - "embeddings.py"
Cohesion: 0.09
Nodes (12): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, _clear_cache(), _FakeEmbedder (+4 more)

### Community 94 - "chunk_text"
Cohesion: 0.29
Nodes (4): chunk_text(), test_chunk_empty_input_returns_empty(), test_chunk_long_text_splits_into_multiple(), test_chunk_short_text_returns_single_chunk()

### Community 95 - "uuid"
Cohesion: 0.26
Nodes (6): account(), _add(), _signed_in(), test_counts_and_isolation(), test_odd_case_ids_round_trip(), two_users()

### Community 97 - "Case Compass requirements and tickets"
Cohesion: 0.12
Nodes (15): Batch 0 - hygiene (serial, small, do first), Batch A - independent, run in parallel, Batch B - after Batch A merged, Batch C - after A1, A3 merged, Batch D - integration, serial, last, Batch E - blocked on the Gemini key, Binding decisions from the owner, Case Compass requirements and tickets (+7 more)

### Community 98 - "hybrid_search.py"
Cohesion: 0.14
Nodes (14): apply_rerank(), fuse(), hybrid_search(), retrieve_candidates(), get_variant(), search(), _reference_bm25(), _seed() (+6 more)

### Community 99 - "test_b2_tester_db.py"
Cohesion: 0.08
Nodes (12): app(), client(), no_publish(), origin(), test_blank_and_case_ids_stay_isolated_between_users(), test_invisible_only_case_id_is_no_case(), test_stored_unicode_blank_case_ids_are_not_cases(), _add() (+4 more)

### Community 100 - "documents.py"
Cohesion: 0.10
Nodes (20): _check_quota(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _persist(), _queue() (+12 more)

### Community 101 - "asyncio"
Cohesion: 0.14
Nodes (6): _fresh_reader_state(), cmd(), express_turns(), many(), main(), sample()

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
Cohesion: 0.16
Nodes (11): SlidingWindowLimiter, FakeClock, test_allows_up_to_limit_then_blocks(), test_check_does_not_record_and_clear_forgets(), test_check_with_limit_zero_is_off(), test_keys_are_independent(), test_rejected_hits_are_not_counted(), test_window_slides() (+3 more)

### Community 106 - "with"
Cohesion: 0.15
Nodes (13): with, cache, cache-dependency-path, cache-from, cache-to, context, enable-cache, if-no-files-found (+5 more)

### Community 108 - "test_pip_audit_gate.py"
Cohesion: 0.24
Nodes (5): test_expired_waiver_fails_again(), test_report_missing_the_app_dependencies_is_flagged(), test_waived_finding_passes(), test_waiver_for_other_id_does_not_cover_new_advisory(), _waiver()

### Community 109 - "types"
Cohesion: 0.18
Nodes (5): RetrievedChunk, RecordingClient, run(), _run(), test_hostile_text_only_inside_single_fenced_block()

### Community 110 - "test_rabbitmq.py"
Cohesion: 0.16
Nodes (9): FakeConnection, _flaky_connect(), fake_connect_robust(), test_connect_is_idempotent(), fake_connect_robust(), test_connect_with_retry_does_not_swallow_other_errors(), test_connect_with_retry_gives_up_after_the_timeout(), test_connect_with_retry_timeout_zero_is_a_single_attempt() (+1 more)

### Community 111 - "schemas/document.py"
Cohesion: 0.08
Nodes (16): limit_error(), reject_nul(), reject_nul_deep(), _all_finite(), clean_case_id(), _depth(), DocumentCreate, ExtractionReport (+8 more)

### Community 112 - "create_access_token"
Cohesion: 0.19
Nodes (15): create_access_token(), decode_access_token(), test_bearer_header_still_works_without_origin(), test_bearer_write_ignores_csrf(), test_cookie_alone_authenticates_a_read(), test_inactive_user_is_rejected(), test_default_access_token_lifetime_is_15_minutes(), test_each_token_has_a_unique_jti() (+7 more)

### Community 113 - "_HeartbeatTimer"
Cohesion: 0.17
Nodes (6): _HeartbeatTimer, _max_processing_seconds(), test_huge_processing_max_seconds_does_not_crash_the_timer(), test_processing_max_seconds_zero_means_three_times_the_timeout(), test_processing_deadline_defaults_to_three_times_the_timeout_and_is_configurable(), test_timer_beats_before_the_deadline_and_stops_after_it()

### Community 119 - "theme-contrast.test.ts"
Cohesion: 0.18
Nodes (8): css, dark, light, lum(), over(), parse(), ratio(), RGB

### Community 120 - "frontend"
Cohesion: 0.14
Nodes (14): condition, subnet, ipam, ipv4_address, backend, container_name, depends_on, mem_limit (+6 more)

### Community 121 - "test_a1b_tester_db.py"
Cohesion: 0.12
Nodes (14): api(), fake_models(), make_doc(), _row(), session_factory(), _sweep_concurrently(), publish(), run() (+6 more)

### Community 123 - "fair.py"
Cohesion: 0.20
Nodes (12): client(), main(), make_account(), monitor(), readers(), scenario(), hog(), victim() (+4 more)

### Community 124 - "worker"
Cohesion: 0.33
Nodes (6): worker, command, container_name, image, mem_limit, restart

### Community 125 - "_stuck_ids"
Cohesion: 0.20
Nodes (9): _load_stuck(), _stuck_filter(), _stuck_ids(), test_a_hung_embedding_call_is_eventually_treated_as_stuck(), hung_embed(), db(), test_sweeper_does_not_reset_a_slow_live_worker(), slow_embed() (+1 more)

### Community 126 - "math"
Cohesion: 0.32
Nodes (3): _enforce_search_limits(), _retry_headers(), search()

### Community 127 - "json"
Cohesion: 0.20
Nodes (5): evaluate(), load_waivers(), main(), missing_required(), app()

### Community 128 - "test_undecodable_rows.py"
Cohesion: 0.12
Nodes (4): api(), FakeDb, _row(), test_list_falls_back_on_recursion_error()

### Community 129 - "Follow-up defects raised by testers"
Cohesion: 0.09
Nodes (17): child_environment(), worker_command(), test_nul_in_other_text_fields_is_not_a_500(), test_memory_budget_counts_every_process_in_the_backend_container(), test_child_environment_holds_only_safe_variables(), test_native_noise_on_stdout_and_stderr_never_reaches_the_parent(), test_real_worker_command_ignores_dotenv_and_parent_environment(), test_worker_module_does_not_load_the_api_settings() (+9 more)

### Community 130 - "FakeDB"
Cohesion: 0.14
Nodes (4): env(), FakeDB, FakeResult, user()

### Community 131 - "pdf_isolation.py"
Cohesion: 0.07
Nodes (21): _acquire_slot(), _cancel(), _charge(), _discard(), _dispatch(), _empty_work_dir(), _express_slots(), _feed() (+13 more)

### Community 132 - "pdf_worker.py"
Cohesion: 0.18
Nodes (8): apply_limits(), main(), prefer_as_oom_victim(), run(), run_as_process(), test_apply_limits_zero_is_a_noop(), test_worker_memory_error_is_a_plain_error(), test_worker_run_and_main_protocol()

### Community 133 - "sys"
Cohesion: 0.21
Nodes (3): bomb(), image_pdf(), text_pdf()

### Community 136 - "PdfReaderBusyError"
Cohesion: 0.18
Nodes (5): _admit(), _ExpressTimeoutError, PdfReaderBusyError, test_route_answers_busy_with_retry_after(), busy()

### Community 137 - "security.py"
Cohesion: 0.33
Nodes (5): hash_password(), _pw_bytes(), verify_password(), test_long_password_is_handled_like_before(), test_password_hash_verifies()

### Community 140 - "Retest evidence: ticket A3d (defects T-A3-11, T-A3-12, T-A3-13)"
Cohesion: 0.29
Nodes (6): Automated runs (local, Python 3.11, Postgres 16 + pgvector), Files, Gate, Not tested, Retest evidence: ticket A3d (defects T-A3-11, T-A3-12, T-A3-13), Setup

### Community 142 - "report.py"
Cohesion: 0.47
Nodes (3): boot_ci(), load(), main()

### Community 144 - "B2 independent tester evidence (Dashboard, Case detail, Settings and theme)"
Cohesion: 0.40
Nodes (4): B2 independent tester evidence (Dashboard, Case detail, Settings and theme), Files, Results, Setup of the browser run

### Community 145 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

### Community 146 - "test_a3_tester_db.py"
Cohesion: 0.13
Nodes (6): tc(), test_nul_in_create_fields_is_not_500(), test_nul_in_search_and_login_and_upload_form_is_not_500(), test_parallel_uploads_at_last_slot_store_only_one(), test_submitted_text_never_reaches_the_log(), _user()

### Community 148 - "test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader"
Cohesion: 0.40
Nodes (4): test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader(), scenario(), hog(), victim()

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
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1067 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **34 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Tickets` connect `Tickets` to `Case Compass requirements and tickets`, `hybrid_search.py`, `documents.py`, `pytest`, `SlidingWindowLimiter`, `test_auth_routes.py`, `test_login_works_for_account_stored_with_capitals`, `schemas/document.py`, `test_jwt.py`, `test_auth_flow.py`, `test_a1c_retest_db.py`, `rag.py`, `test_a3d_proxy_and_pdf_fairness.py`, `build_messages`, `test_documents_create.py`, `embeddings.py`?**
  _High betweenness centrality (0.049) - this node is a cross-community bridge._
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
- **Should `test_rag_llm.py` be split into smaller, more focused modules?**
  _Cohesion score 0.14624505928853754 - nodes in this community are weakly interconnected._
- **Why does `Follow-up defects raised by testers` connect `Follow-up defects raised by testers` to `Case Compass requirements and tickets`, `test_b2_tester_db.py`, `documents.py`, `test_a3_retest_fixes.py`, `test_pip_audit_gate.py`, `test_requeue.py`, `schemas/document.py`, `sweep_once`, `extract_pdf_text_isolated`, `test_two_accounts_cannot_lock_everyone_else_out_of_the_pdf_reader`, `test_a1c_retest_db.py`, `test_a3d_proxy_and_pdf_fairness.py`, `test_a3_retest2.py`, `embeddings.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Should `run.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12807881773399016 - nodes in this community are weakly interconnected._
- **Why does `Case Compass requirements and tickets` connect `Case Compass requirements and tickets` to `Follow-up defects raised by testers`, `Tickets`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `COVID-19 Force Majeure Possession Delay` and `Meera Raghavan v. Coastline Builders`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._