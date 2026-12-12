# Graph Report - CaseCompass  (2026-12-12)

## Corpus Check
- Corpus is ~21,925 words - fits in a single context window. You may not need a graph.

## Summary
- 894 nodes · 1529 edges · 74 communities (49 shown, 25 thin omitted)
- Extraction: 94% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 84 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Frontend API & Dependencies
- Migrations & Document Routes
- Project Overview PDF Concepts
- Settings & Configuration
- Frontend Dev Tooling
- Docs, Plans & Agent Rules
- Embedding Service
- PDF Extraction Report
- Sliding-Window Rate Limiter
- Password & JWT Security
- TypeScript Config
- Upload Route Tests
- Dashboard Screenshot
- Health Check Tests
- Documents Page Screenshot
- LLM Resilience Tests
- Auth Dependencies & DB Session
- Search Citations Screenshot
- RabbitMQ Client
- RAG Orchestrator
- User Isolation Screenshot
- Text Chunker
- Compose Service Dependencies
- Search Answer Screenshot
- CI Step Definitions
- FastAPI App Entrypoint
- Search Endpoint & Limits
- Document Action Tests
- Route Test Fakes
- Compose Backend Env Vars
- Partial Scan Warning Screenshot
- CI Workflow Jobs
- Health Endpoints
- Search Route Tests
- Compose Build Config
- Compose Postgres Service
- CI Functional Job
- Document Schemas
- Hybrid Search (ts_rank_cd)
- Compose Volumes & Redis
- CI Postgres Service
- Login & Register Routes
- Logging Setup
- URL Redaction Tests
- User Schemas
- Pytest Fixtures
- Compose Backend Service
- Compose RabbitMQ Service
- Compose Healthchecks
- Login Screenshot
- Register Screenshot
- CI Frontend Job
- LLMUnavailableError
- Fake LLM Client
- CI Env Vars
- Favicon Branding
- CI Triggers
- Current User Route
- Vite Env Types
- RTK Query Hooks Export
- Backend Project Metadata

## God Nodes (most connected - your core abstractions)
1. `User` - 21 edges
2. `compilerOptions` - 18 edges
3. `extract_pdf_text()` - 17 edges
4. `Settings` - 16 edges
5. `Document` - 15 edges
6. `_generate()` - 14 edges
7. `SlidingWindowLimiter` - 13 edges
8. `App()` - 13 edges
9. `get_current_user()` - 12 edges
10. `upload_document()` - 11 edges

## Surprising Connections (you probably didn't know these)
- `Gap: No Labeled Retrieval Benchmark` --semantically_similar_to--> `Known Limitations and Improvements`  [INFERRED] [semantically similar]
  graphify-out/transcripts/CaseCompass_Walkthrough.txt → README.md
- `Teacher Agent` --references--> `Case Compass (Judicial RAG Application)`  [EXTRACTED]
  .claude/agents/teacher.md → README.md
- `Frontend HTML Entry (index.html)` --implements--> `Frontend (React 18, Redux Toolkit, RTK Query)`  [INFERRED]
  frontend/index.html → README.md
- `Case Compass Walkthrough Video Transcript` --references--> `Testing and Measurement (smoke/unit/functional/frontend, 71% coverage)`  [EXTRACTED]
  graphify-out/transcripts/CaseCompass_Walkthrough.txt → README.md
- `Case Compass Walkthrough Video Transcript` --references--> `Run Fully Offline with Qwen2.5-3B-Instruct (llama.cpp)`  [EXTRACTED]
  graphify-out/transcripts/CaseCompass_Walkthrough.txt → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Case Compass Ingestion-to-Answer RAG Flow** — readme_pdf_text_extraction, readme_ingestion_queue, readme_chunking, readme_embeddings_minilm, readme_hybrid_retrieval, readme_answer_generation [EXTRACTED 1.00]
- **User-Scoped Retrieval Isolation across docs** — readme_per_user_isolation, medical_research_idea_user_scoped_rag, plancasecompass_prompt_verification, graphify_out_transcripts_casecompass_walkthrough_video_transcript [INFERRED 0.85]
- **RAG Question-Answering Flow** — docs_casecompass_project_overview_embedding_minilm, docs_casecompass_project_overview_hybrid_search, docs_casecompass_project_overview_user_isolation, docs_casecompass_project_overview_grounded_prompting, docs_casecompass_project_overview_gemini_llm [EXTRACTED 1.00]
- **Async Ingestion Pipeline** — docs_casecompass_project_overview_fastapi_backend, docs_casecompass_project_overview_pdf_extraction, docs_casecompass_project_overview_rabbitmq_ingest_queue, docs_casecompass_project_overview_ingest_worker, docs_casecompass_project_overview_chunking, docs_casecompass_project_overview_embedding_minilm, docs_casecompass_project_overview_pgvector_store [EXTRACTED 1.00]
- **Known-Answer Test Targets in Sample Judgment** — samples_meera_raghavan_v_coastline_builders_force_majeure_clause14, samples_meera_raghavan_v_coastline_builders_compensation_9pct, samples_meera_raghavan_v_coastline_builders_parking_charge, docs_casecompass_project_overview_end_to_end_checks [EXTRACTED 1.00]
- **Async Document Ingestion Flow** — docs_screenshots_03_documents_queue_ingestion_job_button, docs_screenshots_03_documents_rabbitmq_ingestion_worker, docs_screenshots_03_documents_chunking_and_embedding, docs_screenshots_03_documents_document_status_badge [INFERRED 0.85]
- **Document Ingestion Pipeline (upload -> queue -> chunk/embed -> ready)** — docs_screenshots_04_dashboard_upload_case_file_button, docs_screenshots_04_dashboard_ingestion_queue_card, docs_screenshots_04_dashboard_asynchronous_vector_chunking, docs_screenshots_04_dashboard_embedded_chunks_card, docs_screenshots_04_dashboard_document_status_ready [INFERRED 0.75]
- **RAG Search Flow: query -> hybrid retrieval -> chunks -> cited answer** — docs_screenshots_05_search_answer_search_query_form, docs_screenshots_05_search_answer_hybrid_vector_keyword_search, docs_screenshots_05_search_answer_retrieved_context_chunks, docs_screenshots_05_search_answer_synthesized_rag_answer [INFERRED 0.85]
- **Query -> Hybrid Retrieval -> Cited RAG Answer flow** — docs_screenshots_06_search_citations_search_query_form, docs_screenshots_06_search_citations_hybrid_vector_keyword_search, docs_screenshots_06_search_citations_retrieved_context_chunks, docs_screenshots_06_search_citations_synthesized_rag_answer, docs_screenshots_06_search_citations_inline_citations [INFERRED 0.85]
- **Tenant isolation demo: second user query yields zero chunks and refusal answer** — docs_screenshots_07_isolation_second_user, docs_screenshots_07_isolation_covid_delay_query, docs_screenshots_07_isolation_retrieved_context_chunks, docs_screenshots_07_isolation_empty_answer [INFERRED 0.85]
- **Partial scan disclosure flow: detect missing text layer, warn on upload, show pages read on document card** — docs_screenshots_08_partial_scan_warning_text_layer_detection, docs_screenshots_08_partial_scan_warning_scanned_pages_warning, docs_screenshots_08_partial_scan_warning_document_card_pages_read, docs_screenshots_08_partial_scan_warning_ocr_recommendation [INFERRED 0.85]

## Communities (74 total, 25 thin omitted)

### Community 0 - "Frontend API & Dependencies"
Cohesion: 0.05
Nodes (49): dependencies, lucide-react@^0.344.0, react@^18.2.0, react-dom@^18.2.0, react-redux@^9.1.0, react-router-dom@^6.22.0, @reduxjs/toolkit@^2.2.0, apiSlice (+41 more)

### Community 1 - "Migrations & Document Routes"
Cohesion: 0.07
Nodes (18): upgrade(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _queue(), retry_document() (+10 more)

### Community 2 - "Project Overview PDF Concepts"
Cohesion: 0.08
Nodes (28): Case Compass (Project Overview), Cross-Encoder Re-ranker (proposed), Docker Images and Compose Stack, Failed Document Retry, End-to-End Checks with Known Document, FastAPI Backend (stateless API, JWT auth), Planned Improvements, GitHub Actions CI (+20 more)

### Community 3 - "Settings & Configuration"
Cohesion: 0.09
Nodes (12): get_settings(), Settings, test_register_login_me(), test_cors_origins_accepts_comma_separated(), test_cors_origins_accepts_json_list(), test_database_url_uses_psycopg_driver(), test_production_accepts_safe_config(), test_production_rejects_debug() (+4 more)

### Community 4 - "Frontend Dev Tooling"
Cohesion: 0.07
Nodes (34): devDependencies, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0, @types/node@^20.11.0, @types/react@^18.2.55, @types/react-dom@^18.2.19, typescript@^5.2.2 (+26 more)

### Community 5 - "Docs, Plans & Agent Rules"
Cohesion: 0.08
Nodes (29): Teacher Agent, Frontend HTML Entry (index.html), Case Compass Walkthrough Video Transcript, Learn Mode (study/flashcards), MediQuery Navigator (medical RAG project spec), User-Scoped RAG for Medical Documents, Plan: Case Compass RAG Judicial AI Platform, Redis Session/Cache Layer (planned) (+21 more)

### Community 6 - "Embedding Service"
Cohesion: 0.09
Nodes (11): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, _clear_cache(), _FakeEmbedder (+3 more)

### Community 7 - "PDF Extraction Report"
Cohesion: 0.15
Nodes (14): extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, _make_pdf(), _scan_pixmap(), test_blank_and_photo_pages_are_reported(), test_blank_pdf_raises() (+6 more)

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.17
Nodes (7): SlidingWindowLimiter, FakeClock, test_allows_up_to_limit_then_blocks(), test_keys_are_independent(), test_rejected_hits_are_not_counted(), test_window_slides(), test_zero_limit_disables()

### Community 9 - "Password & JWT Security"
Cohesion: 0.16
Nodes (7): create_access_token(), decode_access_token(), hash_password(), verify_password(), test_jwt_bad_token_returns_none(), test_jwt_roundtrip(), test_password_hash_verifies()

### Community 10 - "TypeScript Config"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 11 - "Upload Route Tests"
Cohesion: 0.16
Nodes (9): FakeDb, _pdf(), test_upload_blank_pdf(), test_upload_non_pdf_content(), test_upload_partly_scanned_pdf_reports_skipped_pages(), test_upload_too_large(), test_upload_valid_pdf(), test_upload_wrong_extension() (+1 more)

### Community 12 - "Dashboard Screenshot"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 13 - "Health Check Tests"
Cohesion: 0.17
Nodes (7): _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint(), test_ready_returns_503_when_db_down()

### Community 14 - "Documents Page Screenshot"
Cohesion: 0.18
Nodes (15): AI Search, Case ID Tag, Document Chunking and Embedding, Delete Document Action, Document Card (Meera Raghavan v. Coastline Builders), Document Ingestion Status Badge (READY), Documents Page Screenshot, Queue Ingestion Job Button (+7 more)

### Community 15 - "LLM Resilience Tests"
Cohesion: 0.27
Nodes (10): _generate(), _reply(), _status_error(), test_bad_request_maps_to_502(), test_missing_api_key_is_reported_not_crashed(), test_outgoing_calls_are_capped(), test_rate_limit_maps_to_503_with_retry_after(), test_server_error_maps_to_503() (+2 more)

### Community 17 - "Search Citations Screenshot"
Cohesion: 0.21
Nodes (13): AI Search Page Screenshot (AI Judicial Research Assistant), Filter Case ID Dropdown, Force Majeure Clause (COVID-19 delay), Hybrid Vector + Keyword Search, Inline Numbered Citations, Meera Raghavan v. Coastline Builders (fictional test case), Relevance Score Badge, Retrieved Context Chunks List (+5 more)

### Community 19 - "RAG Orchestrator"
Cohesion: 0.20
Nodes (4): answer_question(), _get_client(), _retry_after(), test_client_uses_configured_timeout_and_retries()

### Community 20 - "User Isolation Screenshot"
Cohesion: 0.21
Nodes (12): AI Judicial Research Assistant, AI Search Screen - User Isolation Demo (Second User), Filter Case ID (All My Cases), Query: COVID-19 pandemic excuse for possession delay, Empty Answer (I could not find that in your documents), Hybrid Vector + Keyword Search, Retrieved Context Chunks (0), Second User (logged-in account) (+4 more)

### Community 21 - "Text Chunker"
Cohesion: 0.29
Nodes (4): chunk_text(), test_chunk_empty_input_returns_empty(), test_chunk_long_text_splits_into_multiple(), test_chunk_short_text_returns_single_chunk()

### Community 22 - "Compose Service Dependencies"
Cohesion: 0.20
Nodes (11): depends_on, postgres, rabbitmq, redis, condition, condition, condition, worker (+3 more)

### Community 23 - "Search Answer Screenshot"
Cohesion: 0.24
Nodes (11): AI Search Page (AI Judicial Research Assistant), Filter Case ID Dropdown, COVID-19 Force Majeure Possession Delay, Hybrid Vector + Keyword Search, Meera Raghavan v. Coastline Builders, Retrieved Context Chunks List, Search Query Form (Run Search), Synthesized RAG Answer Panel (+3 more)

### Community 24 - "CI Step Definitions"
Cohesion: 0.29
Nodes (11): steps, steps, steps, name, run, uses, with, cache (+3 more)

### Community 26 - "Search Endpoint & Limits"
Cohesion: 0.33
Nodes (4): _enforce_search_limits(), _retry_headers(), search(), SearchRequest

### Community 27 - "Document Action Tests"
Cohesion: 0.31
Nodes (6): _doc(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_retry_failed_document_requeues(), test_retry_non_failed_document_is_409(), test_retry_other_users_document_is_404()

### Community 28 - "Route Test Fakes"
Cohesion: 0.20
Nodes (3): FakeDb, setup(), _with()

### Community 29 - "Compose Backend Env Vars"
Cohesion: 0.31
Nodes (10): environment, APP_ENV, CORS_ORIGINS, DATABASE_URL, DEBUG, EMBEDDING_CACHE_DIR, JWT_SECRET_KEY, RABBITMQ_URL (+2 more)

### Community 30 - "Partial Scan Warning Screenshot"
Cohesion: 0.22
Nodes (10): Document Card with Pages Read (30/60) and PENDING Status, OCR Re-upload Recommendation, Partial Scan Warning Screen (Documents page), Queue Ingestion Job Action, Scanned Pages Warning Banner, Text Layer Detection (scanned page detection), Top Navigation (Dashboard, Documents, AI Search, Settings), Upload Case File Panel (+2 more)

### Community 31 - "CI Workflow Jobs"
Cohesion: 0.20
Nodes (9): defaults, name, runs-on, concurrency, cancel-in-progress, group, jobs, backend-fast (+1 more)

### Community 34 - "Search Route Tests"
Cohesion: 0.31
Nodes (5): SearchResponse, _ok(), setup(), test_per_user_minute_limit_returns_429(), test_search_returns_answer()

### Community 35 - "Compose Build Config"
Cohesion: 0.28
Nodes (9): build, context, dockerfile, build, container_name, depends_on, ports, frontend (+1 more)

### Community 36 - "Compose Postgres Service"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 37 - "CI Functional Job"
Cohesion: 0.22
Nodes (9): name, needs, runs-on, services, backend-functional, image, options, ports (+1 more)

### Community 38 - "Document Schemas"
Cohesion: 0.36
Nodes (4): DocumentCreate, DocumentRead, ExtractionReport, SearchHit

### Community 40 - "Compose Volumes & Redis"
Cohesion: 0.25
Nodes (7): container_name, image, ports, services, redis, volumes, postgres_data

### Community 41 - "CI Postgres Service"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports, postgres

### Community 44 - "URL Redaction Tests"
Cohesion: 0.43
Nodes (3): redact_url(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

### Community 45 - "User Schemas"
Cohesion: 0.43
Nodes (4): Token, UserCreate, UserLogin, UserRead

### Community 47 - "Compose Backend Service"
Cohesion: 0.33
Nodes (7): container_name, env_file, ports, path, required, backend, env_file

### Community 48 - "Compose RabbitMQ Service"
Cohesion: 0.29
Nodes (7): RABBITMQ_DEFAULT_PASS, RABBITMQ_DEFAULT_USER, container_name, environment, image, ports, rabbitmq

### Community 49 - "Compose Healthchecks"
Cohesion: 0.57
Nodes (7): interval, retries, test, timeout, healthcheck, healthcheck, healthcheck

### Community 50 - "Login Screenshot"
Cohesion: 0.33
Nodes (7): Email/Password Authentication, Judicial Documents, Login Form (email + password, Sign In), CaseCompass Login Page Screenshot, RAG Search, Register Now Link, Top Navbar (CaseCompass logo, Login/Register buttons)

### Community 51 - "Register Screenshot"
Cohesion: 0.33
Nodes (7): CaseCompass Brand, Dark Theme UI Design, Register Page Screenshot, Registration Form (Create Account), Sign In Link, Top Navigation Bar, User-Isolated AI Legal Research

### Community 52 - "CI Frontend Job"
Cohesion: 0.29
Nodes (7): defaults, run, defaults, name, runs-on, frontend, working-directory

### Community 53 - "LLMUnavailableError"
Cohesion: 0.40
Nodes (3): LLMUnavailableError, test_llm_failure_returns_friendly_error(), _fail()

### Community 54 - "Fake LLM Client"
Cohesion: 0.33
Nodes (3): FakeClient, use_client(), _use()

### Community 55 - "CI Env Vars"
Cohesion: 0.33
Nodes (6): env, DATABASE_URL, JWT_SECRET_KEY, RABBITMQ_URL, REDIS_URL, RUN_FUNCTIONAL_TESTS

### Community 56 - "Favicon Branding"
Cohesion: 0.40
Nodes (5): Brand Blue #3b82f6, CaseCompass Brand Identity (navigation/guidance metaphor), Compass Dial Ring, CaseCompass Favicon (Compass Logo), Compass Needle (diagonal rhombus)

### Community 57 - "CI Triggers"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

## Ambiguous Edges - Review These
- `Embeddings (all-MiniLM-L6-v2, 384-dim, fastembed/HF)` → `Root Python Requirements (FastAPI, aio-pika, langchain, pgvector, torch)`  [AMBIGUOUS]
  requirements.txt · relation: conceptually_related_to
- `Meera Raghavan v. Coastline Builders` → `COVID-19 Force Majeure Possession Delay`  [AMBIGUOUS]
  docs/screenshots/05-search-answer.jpg · relation: conceptually_related_to

## Knowledge Gaps
- **48 isolated node(s):** `case-compass-backend`, `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `Teacher Agent`, `PDF Text Extraction (PyMuPDF, per-page report)`, `LLM Resilience and Rate Limits` (+43 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 368 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `Migrations & Document Routes` to `Auth Dependencies & DB Session`, `Login & Register Routes`, `Search Endpoint & Limits`, `Current User Route`?**
  _High betweenness centrality (0.013) - this node is a cross-community bridge._
- **Are the 12 inferred relationships involving `User` (e.g. with `get_current_user()` and `login()`) actually correct?**
  _`User` has 12 INFERRED edges - model-reasoned connections that need verification._
- **What connects `case-compass-backend`, `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `Teacher Agent` to the rest of the system?**
  _48 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend API & Dependencies` be split into smaller, more focused modules?**
  _Cohesion score 0.05041797283176593 - nodes in this community are weakly interconnected._
- **Why does `RabbitMQClient` connect `RabbitMQ Client` to `Queue Glue & HNSW Migration`?**
  _High betweenness centrality (0.009) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Embeddings (all-MiniLM-L6-v2, 384-dim, fastembed/HF)` and `Root Python Requirements (FastAPI, aio-pika, langchain, pgvector, torch)`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._
- **What is the exact relationship between `Meera Raghavan v. Coastline Builders` and `COVID-19 Force Majeure Possession Delay`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._