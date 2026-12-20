# Graph Report - CaseCompass  (2026-12-12)

## Corpus Check
- 110 files · ~92,898 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 25 file(s) not represented in the graph (top: .jsonl 13, (none) 7, .example 1)

## Summary
- 1004 nodes · 1795 edges · 68 communities (45 shown, 23 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 87 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `c75a5bde`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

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
- auth.py
- TypeScript Config
- Upload Route Tests
- Dashboard Screenshot
- main.py
- Documents Page Screenshot
- search.py
- run.py
- Search Citations Screenshot
- ingest_worker.py
- test_embeddings.py
- User Isolation Screenshot
- report.py
- Compose Service Dependencies
- Search Answer Screenshot
- CI Step Definitions
- legacy.py
- Retrieval evaluation (RAGAS)
- test_document_actions.py
- render.js
- Compose Backend Env Vars
- Partial Scan Warning Screenshot
- CI Workflow Jobs
- json
- summary_test.md
- db
- Compose Build Config
- Compose Postgres Service
- CI Functional Job
- pdf-source/README.md
- hybrid_search.py
- Compose Volumes & Redis
- CI Postgres Service
- Meera Raghavan v. Coastline Builders (sample judgment)
- Compose Backend Service
- Compose RabbitMQ Service
- Compose Healthchecks
- Login Screenshot
- Register Screenshot
- CI Frontend Job
- CI Env Vars
- Favicon Branding
- CI Triggers
- Vite Env Types
- RTK Query Hooks Export
- Backend Project Metadata

## God Nodes (most connected - your core abstractions)
1. `User` - 23 edges
2. `compilerOptions` - 18 edges
3. `Document` - 17 edges
4. `extract_pdf_text()` - 17 edges
5. `Settings` - 16 edges
6. `retrieve_candidates()` - 14 edges
7. `_generate()` - 14 edges
8. `SlidingWindowLimiter` - 13 edges
9. `App()` - 13 edges
10. `get_current_user()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `End-to-End Checks with Known Document` --references--> `Car-Parking Charge Rs 3,50,000 set aside (unfair trade practice)`  [EXTRACTED]
  docs/CaseCompass_Project_Overview.pdf → samples/Meera_Raghavan_v_Coastline_Builders.pdf
- `Frontend HTML Entry (index.html)` --implements--> `Frontend (React 18, Redux Toolkit, RTK Query)`  [INFERRED]
  frontend/index.html → README.md
- `Teacher Agent` --references--> `Case Compass (Judicial RAG Application)`  [EXTRACTED]
  .claude/agents/teacher.md → README.md
- `login()` --uses--> `User`  [INFERRED]
  backend/app/api/routes/auth.py → backend/app/models/user.py
- `me()` --uses--> `User`  [INFERRED]
  backend/app/api/routes/auth.py → backend/app/models/user.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Case Compass Ingestion-to-Answer RAG Flow** — readme_pdf_text_extraction, readme_ingestion_queue, readme_chunking, readme_embeddings_minilm, readme_hybrid_retrieval, readme_answer_generation [EXTRACTED 1.00]
- **Async Ingestion Pipeline** — docs_casecompass_project_overview_fastapi_backend, docs_casecompass_project_overview_pdf_extraction, docs_casecompass_project_overview_rabbitmq_ingest_queue, docs_casecompass_project_overview_ingest_worker, docs_casecompass_project_overview_chunking, docs_casecompass_project_overview_embedding_minilm, docs_casecompass_project_overview_pgvector_store [EXTRACTED 1.00]
- **RAG Question-Answering Flow** — docs_casecompass_project_overview_embedding_minilm, docs_casecompass_project_overview_hybrid_search, docs_casecompass_project_overview_user_isolation, docs_casecompass_project_overview_grounded_prompting, docs_casecompass_project_overview_gemini_llm [EXTRACTED 1.00]
- **Known-Answer Test Targets in Sample Judgment** — samples_meera_raghavan_v_coastline_builders_force_majeure_clause14, samples_meera_raghavan_v_coastline_builders_compensation_9pct, samples_meera_raghavan_v_coastline_builders_parking_charge, docs_casecompass_project_overview_end_to_end_checks [EXTRACTED 1.00]
- **Document Ingestion Pipeline (upload -> queue -> chunk/embed -> ready)** — docs_screenshots_04_dashboard_upload_case_file_button, docs_screenshots_04_dashboard_ingestion_queue_card, docs_screenshots_04_dashboard_asynchronous_vector_chunking, docs_screenshots_04_dashboard_embedded_chunks_card, docs_screenshots_04_dashboard_document_status_ready [INFERRED 0.75]
- **Async Document Ingestion Flow** — docs_screenshots_03_documents_queue_ingestion_job_button, docs_screenshots_03_documents_rabbitmq_ingestion_worker, docs_screenshots_03_documents_chunking_and_embedding, docs_screenshots_03_documents_document_status_badge [INFERRED 0.85]
- **RAG Search Flow: query -> hybrid retrieval -> chunks -> cited answer** — docs_screenshots_05_search_answer_search_query_form, docs_screenshots_05_search_answer_hybrid_vector_keyword_search, docs_screenshots_05_search_answer_retrieved_context_chunks, docs_screenshots_05_search_answer_synthesized_rag_answer [INFERRED 0.85]
- **Query -> Hybrid Retrieval -> Cited RAG Answer flow** — docs_screenshots_06_search_citations_search_query_form, docs_screenshots_06_search_citations_hybrid_vector_keyword_search, docs_screenshots_06_search_citations_retrieved_context_chunks, docs_screenshots_06_search_citations_synthesized_rag_answer, docs_screenshots_06_search_citations_inline_citations [INFERRED 0.85]
- **Tenant isolation demo: second user query yields zero chunks and refusal answer** — docs_screenshots_07_isolation_second_user, docs_screenshots_07_isolation_covid_delay_query, docs_screenshots_07_isolation_retrieved_context_chunks, docs_screenshots_07_isolation_empty_answer [INFERRED 0.85]
- **Partial scan disclosure flow: detect missing text layer, warn on upload, show pages read on document card** — docs_screenshots_08_partial_scan_warning_text_layer_detection, docs_screenshots_08_partial_scan_warning_scanned_pages_warning, docs_screenshots_08_partial_scan_warning_document_card_pages_read, docs_screenshots_08_partial_scan_warning_ocr_recommendation [INFERRED 0.85]

## Communities (68 total, 23 thin omitted)

### Community 0 - "Frontend API & Dependencies"
Cohesion: 0.05
Nodes (50): dependencies, lucide-react@^0.344.0, react@^18.2.0, react-dom@^18.2.0, react-redux@^9.1.0, react-router-dom@^6.22.0, @reduxjs/toolkit@^2.2.0, apiSlice (+42 more)

### Community 1 - "Migrations & Document Routes"
Cohesion: 0.07
Nodes (17): upgrade(), get_current_user(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _queue() (+9 more)

### Community 2 - "Project Overview PDF Concepts"
Cohesion: 0.08
Nodes (28): Case Compass (Project Overview), Cross-Encoder Re-ranker (proposed), Docker Images and Compose Stack, Failed Document Retry, End-to-End Checks with Known Document, FastAPI Backend (stateless API, JWT auth), Planned Improvements, GitHub Actions CI (+20 more)

### Community 3 - "Settings & Configuration"
Cohesion: 0.10
Nodes (12): get_settings(), Settings, test_register_login_me(), test_cors_origins_accepts_comma_separated(), test_cors_origins_accepts_json_list(), test_database_url_uses_psycopg_driver(), test_production_accepts_safe_config(), test_production_rejects_debug() (+4 more)

### Community 4 - "Frontend Dev Tooling"
Cohesion: 0.07
Nodes (33): devDependencies, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0, @types/node@^20.11.0, @types/react@^18.2.55, @types/react-dom@^18.2.19, typescript@^5.2.2 (+25 more)

### Community 5 - "Docs, Plans & Agent Rules"
Cohesion: 0.08
Nodes (26): Teacher Agent, Frontend HTML Entry (index.html), Learn Mode (study/flashcards), MediQuery Navigator (medical RAG project spec), User-Scoped RAG for Medical Documents, Plan: Case Compass RAG Judicial AI Platform, Redis Session/Cache Layer (planned), Plan Verification Steps (+18 more)

### Community 6 - "Embedding Service"
Cohesion: 0.15
Nodes (7): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, test_local_backend_is_default()

### Community 7 - "PDF Extraction Report"
Cohesion: 0.15
Nodes (14): extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, _make_pdf(), _scan_pixmap(), test_blank_and_photo_pages_are_reported(), test_blank_pdf_raises() (+6 more)

### Community 8 - "Sliding-Window Rate Limiter"
Cohesion: 0.11
Nodes (7): SlidingWindowLimiter, FakeClock, test_allows_up_to_limit_then_blocks(), test_keys_are_independent(), test_rejected_hits_are_not_counted(), test_window_slides(), test_zero_limit_disables()

### Community 9 - "auth.py"
Cohesion: 0.09
Nodes (14): login(), me(), register(), create_access_token(), decode_access_token(), hash_password(), verify_password(), Token (+6 more)

### Community 10 - "TypeScript Config"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 11 - "Upload Route Tests"
Cohesion: 0.16
Nodes (9): FakeDb, _pdf(), test_upload_blank_pdf(), test_upload_non_pdf_content(), test_upload_partly_scanned_pdf_reports_skipped_pages(), test_upload_too_large(), test_upload_valid_pdf(), test_upload_wrong_extension() (+1 more)

### Community 12 - "Dashboard Screenshot"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 13 - "main.py"
Cohesion: 0.07
Nodes (13): health(), ready(), create_app(), lifespan(), app(), client(), _DownEngine, _FakeConn (+5 more)

### Community 14 - "Documents Page Screenshot"
Cohesion: 0.18
Nodes (15): AI Search, Case ID Tag, Document Chunking and Embedding, Delete Document Action, Document Card (Meera Raghavan v. Coastline Builders), Document Ingestion Status Badge (READY), Documents Page Screenshot, Queue Ingestion Job Button (+7 more)

### Community 15 - "search.py"
Cohesion: 0.06
Nodes (33): _enforce_search_limits(), _retry_headers(), search(), DocumentCreate, DocumentRead, ExtractionReport, SearchHit, SearchRequest (+25 more)

### Community 16 - "run.py"
Cohesion: 0.16
Nodes (12): attach_references(), chunk_spans(), database_url(), load_corpus(), load_questions(), norm(), Question, split_of() (+4 more)

### Community 17 - "Search Citations Screenshot"
Cohesion: 0.21
Nodes (13): AI Search Page Screenshot (AI Judicial Research Assistant), Filter Case ID Dropdown, Force Majeure Clause (COVID-19 delay), Hybrid Vector + Keyword Search, Inline Numbered Citations, Meera Raghavan v. Coastline Builders (fictional test case), Relevance Score Badge, Retrieved Context Chunks List (+5 more)

### Community 18 - "ingest_worker.py"
Cohesion: 0.06
Nodes (12): redact_url(), setup_logging(), RabbitMQClient, chunk_text(), _handle_message(), main(), _process_document(), test_chunk_empty_input_returns_empty() (+4 more)

### Community 19 - "test_embeddings.py"
Cohesion: 0.18
Nodes (4): _clear_cache(), _FakeEmbedder, test_empty_batch_skips_model(), test_hf_backend_requires_token()

### Community 20 - "User Isolation Screenshot"
Cohesion: 0.21
Nodes (12): AI Judicial Research Assistant, AI Search Screen - User Isolation Demo (Second User), Filter Case ID (All My Cases), Query: COVID-19 pandemic excuse for possession delay, Empty Answer (I could not find that in your documents), Hybrid Vector + Keyword Search, Retrieved Context Chunks (0), Second User (logged-in account) (+4 more)

### Community 21 - "report.py"
Cohesion: 0.32
Nodes (3): boot_ci(), load(), main()

### Community 22 - "Compose Service Dependencies"
Cohesion: 0.20
Nodes (11): depends_on, postgres, rabbitmq, redis, condition, condition, condition, worker (+3 more)

### Community 23 - "Search Answer Screenshot"
Cohesion: 0.24
Nodes (11): AI Search Page (AI Judicial Research Assistant), Filter Case ID Dropdown, COVID-19 Force Majeure Possession Delay, Hybrid Vector + Keyword Search, Meera Raghavan v. Coastline Builders, Retrieved Context Chunks List, Search Query Form (Run Search), Synthesized RAG Answer Panel (+3 more)

### Community 24 - "CI Step Definitions"
Cohesion: 0.29
Nodes (11): steps, steps, steps, name, run, uses, with, cache (+3 more)

### Community 26 - "Retrieval evaluation (RAGAS)"
Cohesion: 0.29
Nodes (6): Dataset (`dataset/`), How relevance is defined, Metrics (no LLM needed, so every run is repeatable), Retrieval evaluation (RAGAS), Running it, Variants

### Community 27 - "test_document_actions.py"
Cohesion: 0.13
Nodes (9): _doc(), FakeDb, setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_retry_failed_document_requeues(), test_retry_non_failed_document_is_409() (+1 more)

### Community 29 - "Compose Backend Env Vars"
Cohesion: 0.31
Nodes (10): environment, APP_ENV, CORS_ORIGINS, DATABASE_URL, DEBUG, EMBEDDING_CACHE_DIR, JWT_SECRET_KEY, RABBITMQ_URL (+2 more)

### Community 30 - "Partial Scan Warning Screenshot"
Cohesion: 0.22
Nodes (10): Document Card with Pages Read (30/60) and PENDING Status, OCR Re-upload Recommendation, Partial Scan Warning Screen (Documents page), Queue Ingestion Job Action, Scanned Pages Warning Banner, Text Layer Detection (scanned page detection), Top Navigation (Dashboard, Documents, AI Search, Settings), Upload Case File Panel (+2 more)

### Community 31 - "CI Workflow Jobs"
Cohesion: 0.20
Nodes (9): defaults, name, runs-on, concurrency, cancel-in-progress, group, jobs, backend-fast (+1 more)

### Community 35 - "Compose Build Config"
Cohesion: 0.28
Nodes (9): build, context, dockerfile, build, container_name, depends_on, ports, frontend (+1 more)

### Community 36 - "Compose Postgres Service"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 37 - "CI Functional Job"
Cohesion: 0.22
Nodes (9): name, needs, runs-on, services, backend-functional, image, options, ports (+1 more)

### Community 39 - "hybrid_search.py"
Cohesion: 0.08
Nodes (27): rrf(), apply_rerank(), fuse(), hybrid_search(), retrieve_candidates(), RetrievedChunk, _model(), rerank() (+19 more)

### Community 40 - "Compose Volumes & Redis"
Cohesion: 0.25
Nodes (7): container_name, image, ports, services, redis, volumes, postgres_data

### Community 41 - "CI Postgres Service"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports, postgres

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
- `COVID-19 Force Majeure Possession Delay` → `Meera Raghavan v. Coastline Builders`  [AMBIGUOUS]
  docs/screenshots/05-search-answer.jpg · relation: conceptually_related_to
- `Root Python Requirements (FastAPI, aio-pika, langchain, pgvector, torch)` → `Embeddings (all-MiniLM-L6-v2, 384-dim, fastembed/HF)`  [AMBIGUOUS]
  requirements.txt · relation: conceptually_related_to

## Knowledge Gaps
- **51 isolated node(s):** `case-compass-backend`, `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `Document Status (READY)`, `384-dim HuggingFace Embeddings`, `Top Navigation Bar (Dashboard, Documents, AI Search, Settings)` (+46 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 411 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **23 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `Migrations & Document Routes` to `run.py`, `auth.py`, `search.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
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
}`, `Document Status (READY)` to the rest of the system?**
  _51 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend API & Dependencies` be split into smaller, more focused modules?**
  _Cohesion score 0.05005107252298264 - nodes in this community are weakly interconnected._
- **Why does `upload_document()` connect `Migrations & Document Routes` to `ingest_worker.py`, `PDF Extraction Report`?**
  _High betweenness centrality (0.008) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `COVID-19 Force Majeure Possession Delay` and `Meera Raghavan v. Coastline Builders`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._
- **What is the exact relationship between `Root Python Requirements (FastAPI, aio-pika, langchain, pgvector, torch)` and `Embeddings (all-MiniLM-L6-v2, 384-dim, fastembed/HF)`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._