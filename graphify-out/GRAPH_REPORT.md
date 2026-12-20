# Graph Report - agent-a71f9cef8e1d40a3c  (2026-12-20)

## Corpus Check
- 186 files · ~152,241 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 27 file(s) not represented in the graph (top: .jsonl 13, (none) 8, .conf 2)

## Summary
- 2122 nodes · 4277 edges · 141 communities (108 shown, 33 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 204 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `4d091dbd`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- documents.py
- test_search_route.py
- test_fusion.py
- run.py
- create_access_token
- test_a1b_retest.py
- App.tsx
- test_undecodable_rows.py
- Sliding-Window Rate Limiter
- auth.py
- pytest
- Upload Route Tests
- Dashboard Screenshot
- test_upload_route.py
- main.tsx
- test_ingest_worker.py
- Welcome Hero Panel
- requeue.py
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
- rag.py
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
- test_a1b_tester.py
- jobs
- ingest_worker.py
- case-compass-backend
- test_ingest_worker_db.py
- test_auth_routes.py
- test_requeue.py
- test_jwt.py
- test_cases_route.py
- helpers.tsx
- test_auth_flow.py
- main.py
- upload_document
- Rules
- test_a1c_retest_db.py
- _HeartbeatTimer
- SlidingWindowLimiter
- FakeDB
- build_messages
- Rules
- _safe_read_rows
- embeddings.py
- chunk_text
- security.py
- FakeIterator
- Case Compass requirements and tickets
- report.py
- test_b2_tester_db.py
- case.py
- datetime
- e2e/package.json
- CaseDetail.tsx
- Okapi BM25 in SQL
- 0001_initial.py
- with
- FakeExchange
- uuid
- legacy.py
- .connect_with_retry
- hybrid_search.py
- retry_delay_seconds
- fake_llm.py
- browser-1/README.md
- cloud-setup.sh
- themeSlice.ts
- frontend
- _FakeDB
- test_env_example.py
- get_case
- worker
- schemas/document.py
- test_prompt_injection.py
- steps
- theme-contrast.test.ts
- test_cases_db.py
- test_sweep_stops_the_batch_when_the_database_is_unreachable
- reranker.py
- FakeClient
- Follow-up defects raised by testers
- B2 independent tester evidence (Dashboard, Case detail, Settings and theme)
- B2 independent retest evidence (fixes for T-B2-1..5)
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
4. `Store` - 28 edges
5. `Document` - 27 edges
6. `User` - 26 edges
7. `_doc()` - 25 edges
8. `process_document()` - 24 edges
9. `Settings` - 23 edges
10. `get_current_user()` - 23 edges

## Surprising Connections (you probably didn't know these)
- `Verification runs (2026-12-20, this worktree)` --references--> `test_register_login_me()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_auth_flow.py
- `CC-016 Make the functional suite repeatable` --references--> `test_register_login_me()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/tests/functional/test_auth_flow.py
- `CC-062 Sessions` --references--> `get_current_user()`  [INFERRED]
  docs/REQUIREMENTS.md → backend/app/api/deps.py
- `Okapi BM25 in SQL` --semantically_similar_to--> `Okapi BM25 in SQL`  [INFERRED] [semantically similar]
  docs/pdf-source/overview.html → README.md
- `CC-022 Re-queue stuck documents` --references--> `_queue()`  [INFERRED]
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

## Communities (141 total, 33 thin omitted)

### Community 0 - "documents.py"
Cohesion: 0.15
Nodes (6): Base, TimestampMixin, DocumentChunk, Document, User, main()

### Community 1 - "test_search_route.py"
Cohesion: 0.11
Nodes (12): search(), SearchResponse, answer_question(), LLMUnavailableError, _ok(), setup(), test_llm_failure_returns_friendly_error(), _fail() (+4 more)

### Community 2 - "test_fusion.py"
Cohesion: 0.20
Nodes (11): rrf(), _chunk(), test_fuse_scores_are_between_zero_and_one(), test_fuse_single_branch_uses_that_branch_only(), test_rerank_failure_keeps_fused_order(), test_rerank_reorders_and_sets_scores(), test_reranker_returns_none_when_model_fails(), test_rrf_item_in_both_lists_beats_single_list_items() (+3 more)

### Community 3 - "run.py"
Cohesion: 0.16
Nodes (12): attach_references(), chunk_spans(), database_url(), load_corpus(), load_questions(), norm(), Question, split_of() (+4 more)

### Community 4 - "create_access_token"
Cohesion: 0.19
Nodes (15): create_access_token(), decode_access_token(), test_bearer_header_still_works_without_origin(), test_bearer_write_ignores_csrf(), test_cookie_alone_authenticates_a_read(), test_inactive_user_is_rejected(), test_default_access_token_lifetime_is_15_minutes(), test_each_token_has_a_unique_jti() (+7 more)

### Community 5 - "test_a1b_retest.py"
Cohesion: 0.07
Nodes (24): get_settings(), Settings, test_empty_case_id_is_not_a_case(), api(), _post(), test_deadline_shorter_than_the_beat_interval_sends_no_beat(), test_deeply_nested_metadata_is_rejected_not_500(), test_huge_integer_in_metadata_is_rejected_not_500() (+16 more)

### Community 6 - "App.tsx"
Cohesion: 0.14
Nodes (20): App(), useAppDispatch(), useAppSelector, ProtectedRoute(), Navbar(), closeMenu(), handleLogout(), MODES (+12 more)

### Community 7 - "test_undecodable_rows.py"
Cohesion: 0.06
Nodes (13): health(), ready(), _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint() (+5 more)

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.07
Nodes (38): devDependencies, eslint@^10.17.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1, globals@^17.15.0, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0 (+30 more)

### Community 9 - "auth.py"
Cohesion: 0.12
Nodes (15): _clear_auth_cookies(), _client_ip(), login(), logout(), me(), refresh(), register(), _set_auth_cookies() (+7 more)

### Community 10 - "pytest"
Cohesion: 0.07
Nodes (32): _normalise(), verify_csrf(), extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, _request(), test_allowed_origin_passes() (+24 more)

### Community 11 - "Upload Route Tests"
Cohesion: 0.12
Nodes (13): _doc(), FakeDb, _real_doc(), setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_failed_document_returns_short_fixed_reason_not_internals() (+5 more)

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
Cohesion: 0.06
Nodes (37): TransientError, _doc(), env(), run(), FakeSession, Store, test_attempts_already_exhausted_fails_without_embedding(), test_database_error_on_write_is_transient() (+29 more)

### Community 16 - "Welcome Hero Panel"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 17 - "requeue.py"
Cohesion: 0.15
Nodes (7): redact_url(), setup_logging(), main(), _sweep_forever(), _main(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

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
Cohesion: 0.26
Nodes (14): steps, steps, steps, name, runs-on, steps, steps, steps (+6 more)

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
Nodes (55): CC-005 JWT and auth-library hardening, CC-012 PDF per-page extraction report, CC-016 Make the functional suite repeatable, CC-021 Idempotent ingestion (no duplicate chunks), CC-023 Consumer failure handling, CC-024 RabbitMQ client behaviour, CC-025 Chunking, CC-026 Embeddings (+47 more)

### Community 39 - "context"
Cohesion: 0.33
Nodes (9): build, context, dockerfile, build, build, build, x-backend-build, build (+1 more)

### Community 40 - "Compose Volumes & Redis"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 41 - "rag.py"
Cohesion: 0.17
Nodes (13): _generate(), _get_client(), _retry_after(), _reply(), _status_error(), test_bad_request_maps_to_502(), test_client_uses_configured_timeout_and_retries(), test_missing_api_key_is_reported_not_crashed() (+5 more)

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
Cohesion: 0.26
Nodes (4): evaluate(), load_waivers(), main(), missing_required()

### Community 66 - "test_rabbitmq.py"
Cohesion: 0.15
Nodes (18): _by_key(), _client(), FakeChannel, FakeMessage, _noop(), test_consume_sets_prefetch_and_declares_queues(), test_malformed_json_goes_to_dlq_and_is_acked(), test_message_is_requeued_if_dead_lettering_itself_fails() (+10 more)

### Community 68 - "test_a1b_tester.py"
Cohesion: 0.09
Nodes (13): ExtractionReport, failure_state(), ingest_state(), mark_failed_raw(), parse_attempts(), public_failure_reason(), valid_extraction(), _handle_doc() (+5 more)

### Community 70 - "jobs"
Cohesion: 0.14
Nodes (15): name, runs-on, env, name, runs-on, timeout-minutes, env, name (+7 more)

### Community 74 - "ingest_worker.py"
Cohesion: 0.12
Nodes (14): meta_dict(), _claim(), _Claim, _embed_with_heartbeat(), _fail(), handle_message(), _heartbeat(), InvalidMessageError (+6 more)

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

### Community 80 - "test_cases_route.py"
Cohesion: 0.12
Nodes (9): api(), FakeDb, FakeResult, test_case_detail_returns_documents(), test_case_id_with_special_characters_reaches_the_handler(), execute(), test_list_cases(), test_list_cases_empty() (+1 more)

### Community 81 - "helpers.tsx"
Cohesion: 0.14
Nodes (22): createStore(), denied, renderApp(), user, user, detail(), mount(), render() (+14 more)

### Community 82 - "test_auth_flow.py"
Cohesion: 0.17
Nodes (13): RefreshToken, hash_token(), issue_refresh_token(), revoke_refresh_token(), rotate_refresh_token(), account(), _login_cookies(), _register_login_me() (+5 more)

### Community 83 - "main.py"
Cohesion: 0.13
Nodes (4): create_app(), lifespan(), app(), client()

### Community 84 - "upload_document"
Cohesion: 0.20
Nodes (8): create_document(), _queue(), _save_and_queue(), upload_document(), CC-010 Create a document from pasted text, CC-011 PDF upload validation, CC-015 Database calls off the event loop, CC-022 Re-queue stuck documents

### Community 85 - "Rules"
Cohesion: 0.12
Nodes (15): 1. Answer first, 2. Kill ceremony, 3. Short word, 4. Articles optional, meaning never, 5. One idea per sentence, 6. Payload verbatim, 7. Tool runs: bounded status, 8. User's language (+7 more)

### Community 86 - "test_a1c_retest_db.py"
Cohesion: 0.08
Nodes (34): _auth(), client(), _exists(), _insert(), _new_user(), session_factory(), test_deeply_nested_metadata_does_not_break_the_list(), test_deeply_nested_pending_row_is_failed_not_left_pending() (+26 more)

### Community 87 - "_HeartbeatTimer"
Cohesion: 0.20
Nodes (5): _HeartbeatTimer, _max_processing_seconds(), test_huge_processing_max_seconds_does_not_crash_the_timer(), test_processing_max_seconds_zero_means_three_times_the_timeout(), test_processing_deadline_defaults_to_three_times_the_timeout_and_is_configurable()

### Community 88 - "SlidingWindowLimiter"
Cohesion: 0.13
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

### Community 92 - "_safe_read_rows"
Cohesion: 0.22
Nodes (8): delete_document(), get_document(), _get_owned(), list_documents(), retry_document(), _retry_undecodable(), _safe_read_rows(), CC-013 List, get, delete, retry documents with owner isolation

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

### Community 99 - "test_b2_tester_db.py"
Cohesion: 0.12
Nodes (8): no_publish(), origin(), test_blank_and_case_ids_stay_isolated_between_users(), _add(), _signed_in(), test_hostile_case_ids_are_isolated_and_never_500(), test_stored_blank_case_ids_are_not_cases(), two_users()

### Community 100 - "case.py"
Cohesion: 0.24
Nodes (5): system_info(), CaseDetail, CaseSummary, SystemInfo, DocumentRead

### Community 101 - "datetime"
Cohesion: 0.19
Nodes (11): _load_stuck(), _stuck_filter(), _stuck_ids(), select_and_update(), _sweep_one(), test_a_hung_embedding_call_is_eventually_treated_as_stuck(), hung_embed(), db() (+3 more)

### Community 102 - "e2e/package.json"
Cohesion: 0.17
Nodes (9): description, devDependencies, @playwright/test@1.49.1, name, private, scripts, test, version (+1 more)

### Community 103 - "CaseDetail.tsx"
Cohesion: 0.14
Nodes (10): CLASS, StatusBadge(), ACTIVE, CaseDetail(), STATUS_ORDER, ACTIVE, Dashboard(), STATUS_ORDER (+2 more)

### Community 104 - "Okapi BM25 in SQL"
Cohesion: 0.40
Nodes (6): V2 BM25 only, Hybrid retrieval build: dense 50 + BM25 50 -> RRF k=60 -> rerank 30 -> 5, Migration 0003_bm25_columns.py, Okapi BM25 in SQL, Data model: users, documents, document_chunks, Alembic migrations 0001 initial, 0002 HNSW, 0003 BM25 columns

### Community 106 - "with"
Cohesion: 0.15
Nodes (13): with, cache, cache-dependency-path, cache-from, cache-to, context, enable-cache, if-no-files-found (+5 more)

### Community 108 - "uuid"
Cohesion: 0.27
Nodes (10): _enforce_search_limits(), _retry_headers(), retrieve_candidates(), _reference_bm25(), _seed(), test_bm25_ranking_matches_reference_and_ignores_other_users(), test_case_filter_scopes_both_branches(), test_keyword_only_hit_survives_fusion() (+2 more)

### Community 110 - ".connect_with_retry"
Cohesion: 0.15
Nodes (9): FakeConnection, _flaky_connect(), fake_connect_robust(), test_connect_is_idempotent(), fake_connect_robust(), test_connect_with_retry_does_not_swallow_other_errors(), test_connect_with_retry_gives_up_after_the_timeout(), test_connect_with_retry_timeout_zero_is_a_single_attempt() (+1 more)

### Community 111 - "hybrid_search.py"
Cohesion: 0.20
Nodes (6): apply_rerank(), fuse(), hybrid_search(), get_variant(), search(), CC-032 Cross-encoder re-ranker with fallback

### Community 119 - "themeSlice.ts"
Cohesion: 0.19
Nodes (12): handleTheme(), choose(), onKeyDown(), option(), initialTheme(), isMode(), readSavedTheme(), saveTheme() (+4 more)

### Community 120 - "frontend"
Cohesion: 0.29
Nodes (7): condition, backend, container_name, depends_on, mem_limit, ports, frontend

### Community 122 - "test_env_example.py"
Cohesion: 0.21
Nodes (5): check(), norm(), _listed_vars(), test_every_env_example_variable_is_a_setting(), test_every_setting_is_documented_in_env_example()

### Community 123 - "get_case"
Cohesion: 0.23
Nodes (7): get_case(), list_cases(), summarize(), _summary_rows(), test_summarize_empty(), test_summarize_merges_statuses_and_orders_newest_first(), test_summarize_null_chunk_sum_is_zero()

### Community 124 - "worker"
Cohesion: 0.22
Nodes (10): env_file, path, required, worker, command, container_name, env_file, image (+2 more)

### Community 125 - "schemas/document.py"
Cohesion: 0.13
Nodes (10): _all_finite(), clean_case_id(), DocumentCreate, SearchHit, SearchRequest, test_blank_becomes_none(), test_nul_in_case_path_is_404_without_a_query(), test_nul_is_rejected_in_bodies() (+2 more)

### Community 126 - "test_prompt_injection.py"
Cohesion: 0.18
Nodes (5): RetrievedChunk, RecordingClient, run(), _run(), test_hostile_text_only_inside_single_fenced_block()

### Community 127 - "steps"
Cohesion: 0.50
Nodes (4): name, runs-on, steps, frontend

### Community 128 - "theme-contrast.test.ts"
Cohesion: 0.18
Nodes (8): css, dark, light, lum(), over(), parse(), ratio(), RGB

### Community 130 - "test_cases_db.py"
Cohesion: 0.31
Nodes (5): _add(), _signed_in(), test_counts_and_isolation(), test_odd_case_ids_round_trip(), two_users()

### Community 131 - "test_sweep_stops_the_batch_when_the_database_is_unreachable"
Cohesion: 0.25
Nodes (3): _DownDb, test_sweep_stops_the_batch_when_the_database_is_unreachable(), factory()

### Community 133 - "FakeClient"
Cohesion: 0.33
Nodes (3): FakeClient, use_client(), _use()

### Community 134 - "Follow-up defects raised by testers"
Cohesion: 0.60
Nodes (4): test_invisible_only_case_id_is_no_case(), test_nul_in_other_text_fields_is_not_a_500(), test_stored_unicode_blank_case_ids_are_not_cases(), Follow-up defects raised by testers

### Community 135 - "B2 independent tester evidence (Dashboard, Case detail, Settings and theme)"
Cohesion: 0.40
Nodes (4): B2 independent tester evidence (Dashboard, Case detail, Settings and theme), Files, Results, Setup of the browser run

### Community 136 - "B2 independent retest evidence (fixes for T-B2-1..5)"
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
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 873 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **33 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Tickets` connect `Tickets` to `Case Compass requirements and tickets`, `test_search_route.py`, `test_a1b_retest.py`, `auth.py`, `test_auth_routes.py`, `hybrid_search.py`, `test_jwt.py`, `upload_document`, `embeddings.py`, `SlidingWindowLimiter`, `build_messages`, `_safe_read_rows`, `schemas/document.py`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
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
- **Should `test_search_route.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11231884057971014 - nodes in this community are weakly interconnected._
- **Why does `get_current_user()` connect `config.py` to `documents.py`, `test_search_route.py`, `create_access_token`, `test_a1b_retest.py`, `test_a1b_tester.py`, `test_undecodable_rows.py`, `Tickets`, `auth.py`, `pytest`, `Upload Route Tests`, `uuid`, `test_upload_route.py`, `test_auth_routes.py`, `test_cases_route.py`, `schemas/document.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Should `test_a1b_retest.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06612244897959184 - nodes in this community are weakly interconnected._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `COVID-19 Force Majeure Possession Delay` and `Meera Raghavan v. Coastline Builders`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._