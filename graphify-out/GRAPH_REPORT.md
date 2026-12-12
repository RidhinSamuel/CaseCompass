# Graph Report - CaseCompass  (2026-12-12)

## Corpus Check
- 85 files · ~21,925 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: (none) 6, .example 1, .ini 1)

## Summary
- 759 nodes · 1353 edges · 62 communities (38 shown, 24 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 60 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b12d070b`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Frontend API & Redux
- rabbitmq.py
- Migrations & Document Routes
- Auth & JWT Dependencies
- with
- rag.py
- Frontend Dev Tooling
- postgres
- Settings & Config
- worker
- Embeddings
- Product Docs & Plans
- Health Checks
- Document Action Tests
- TypeScript Config
- Upload Route Tests
- extract_pdf_text
- CI Service Containers
- RabbitMQ Client
- Vite Env Types
- Graphify Tooling Docs
- Favicon
- API Hook Exports
- Backend Project Meta
- Roadmap
- Testing Tiers
- SlidingWindowLimiter
- test_rag_llm.py
- test_search_route.py
- main.py
- chunk_text
- environment
- backend-fast
- search.py
- schemas/document.py
- ingest_worker.py
- frontend
- backend-functional
- hybrid_search.py
- services
- redact_url
- conftest.py
- backend
- rabbitmq
- healthcheck
- frontend
- LLMUnavailableError
- FakeClient
- env
- on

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
- `Meera Raghavan v. Coastline Builders (fictional test judgment)` --conceptually_related_to--> `PDF Upload via PyMuPDF (POST /api/documents/upload)`  [INFERRED]
  samples/Meera_Raghavan_v_Coastline_Builders.pdf → README.md
- `Frontend index.html App Shell` --implements--> `React 18 + Vite + Redux Toolkit Frontend`  [INFERRED]
  frontend/index.html → README.md
- `login()` --uses--> `User`  [INFERRED]
  backend/app/api/routes/auth.py → backend/app/models/user.py
- `me()` --uses--> `User`  [INFERRED]
  backend/app/api/routes/auth.py → backend/app/models/user.py
- `create_document()` --uses--> `DocumentCreate`  [INFERRED]
  backend/app/api/routes/documents.py → backend/app/schemas/document.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Case Compass Upload/Ingest/Query Pipeline** — readme_fastapi_api, readme_rabbitmq, readme_ingestion_workers, readme_postgresql_pgvector, readme_redis_cache, readme_langchain_hf_models [EXTRACTED 1.00]
- **User-Scoped Retrieval Isolation** — readme_user_scoped_rag, plancasecompass_prompt_chunk_metadata, plancasecompass_prompt_isolation_verification, readme_hybrid_search [INFERRED 0.85]

## Communities (62 total, 24 thin omitted)

### Community 0 - "Frontend API & Redux"
Cohesion: 0.05
Nodes (50): dependencies, lucide-react@^0.344.0, react@^18.2.0, react-dom@^18.2.0, react-redux@^9.1.0, react-router-dom@^6.22.0, @reduxjs/toolkit@^2.2.0, apiSlice (+42 more)

### Community 2 - "Migrations & Document Routes"
Cohesion: 0.07
Nodes (16): upgrade(), get_current_user(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _queue() (+8 more)

### Community 3 - "Auth & JWT Dependencies"
Cohesion: 0.09
Nodes (14): login(), me(), register(), create_access_token(), decode_access_token(), hash_password(), verify_password(), Token (+6 more)

### Community 4 - "with"
Cohesion: 0.29
Nodes (11): steps, steps, steps, name, run, uses, with, cache (+3 more)

### Community 5 - "rag.py"
Cohesion: 0.20
Nodes (4): answer_question(), _get_client(), _retry_after(), test_client_uses_configured_timeout_and_retries()

### Community 6 - "Frontend Dev Tooling"
Cohesion: 0.07
Nodes (33): devDependencies, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0, @types/node@^20.11.0, @types/react@^18.2.55, @types/react-dom@^18.2.19, typescript@^5.2.2 (+25 more)

### Community 7 - "postgres"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 8 - "Settings & Config"
Cohesion: 0.09
Nodes (12): get_settings(), Settings, test_register_login_me(), test_cors_origins_accepts_comma_separated(), test_cors_origins_accepts_json_list(), test_database_url_uses_psycopg_driver(), test_production_accepts_safe_config(), test_production_rejects_debug() (+4 more)

### Community 9 - "worker"
Cohesion: 0.20
Nodes (11): depends_on, postgres, rabbitmq, redis, condition, condition, condition, worker (+3 more)

### Community 10 - "Embeddings"
Cohesion: 0.09
Nodes (11): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, _clear_cache(), _FakeEmbedder (+3 more)

### Community 11 - "Product Docs & Plans"
Cohesion: 0.08
Nodes (26): Teacher Agent, Frontend index.html App Shell, /src/main.tsx Module Entry (#root mount), Learn Mode (flashcards, topic summaries), MediQuery Navigator, Medical User-Scoped RAG with Shared Research Groups, Case Compass Build Plan, Chunk Metadata (user_id, case_id, document_id, permissions, tags, source) (+18 more)

### Community 12 - "Health Checks"
Cohesion: 0.12
Nodes (9): health(), ready(), _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint() (+1 more)

### Community 13 - "Document Action Tests"
Cohesion: 0.13
Nodes (9): _doc(), FakeDb, setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_retry_failed_document_requeues(), test_retry_non_failed_document_is_409() (+1 more)

### Community 14 - "TypeScript Config"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 15 - "Upload Route Tests"
Cohesion: 0.15
Nodes (9): FakeDb, _pdf(), test_upload_blank_pdf(), test_upload_non_pdf_content(), test_upload_partly_scanned_pdf_reports_skipped_pages(), test_upload_too_large(), test_upload_valid_pdf(), test_upload_wrong_extension() (+1 more)

### Community 16 - "extract_pdf_text"
Cohesion: 0.15
Nodes (14): extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, _make_pdf(), _scan_pixmap(), test_blank_and_photo_pages_are_reported(), test_blank_pdf_raises() (+6 more)

### Community 17 - "CI Service Containers"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports, postgres

### Community 37 - "SlidingWindowLimiter"
Cohesion: 0.17
Nodes (7): SlidingWindowLimiter, FakeClock, test_allows_up_to_limit_then_blocks(), test_keys_are_independent(), test_rejected_hits_are_not_counted(), test_window_slides(), test_zero_limit_disables()

### Community 38 - "test_rag_llm.py"
Cohesion: 0.27
Nodes (10): _generate(), _reply(), _status_error(), test_bad_request_maps_to_502(), test_missing_api_key_is_reported_not_crashed(), test_outgoing_calls_are_capped(), test_rate_limit_maps_to_503_with_retry_after(), test_server_error_maps_to_503() (+2 more)

### Community 39 - "test_search_route.py"
Cohesion: 0.19
Nodes (6): get_db(), SearchResponse, _ok(), setup(), test_per_user_minute_limit_returns_429(), test_search_returns_answer()

### Community 41 - "chunk_text"
Cohesion: 0.29
Nodes (4): chunk_text(), test_chunk_empty_input_returns_empty(), test_chunk_long_text_splits_into_multiple(), test_chunk_short_text_returns_single_chunk()

### Community 42 - "environment"
Cohesion: 0.31
Nodes (10): environment, APP_ENV, CORS_ORIGINS, DATABASE_URL, DEBUG, EMBEDDING_CACHE_DIR, JWT_SECRET_KEY, RABBITMQ_URL (+2 more)

### Community 43 - "backend-fast"
Cohesion: 0.20
Nodes (9): defaults, name, runs-on, concurrency, cancel-in-progress, group, jobs, backend-fast (+1 more)

### Community 44 - "search.py"
Cohesion: 0.36
Nodes (3): _enforce_search_limits(), _retry_headers(), search()

### Community 45 - "schemas/document.py"
Cohesion: 0.33
Nodes (5): DocumentCreate, DocumentRead, ExtractionReport, SearchHit, SearchRequest

### Community 46 - "ingest_worker.py"
Cohesion: 0.31
Nodes (3): _handle_message(), main(), _process_document()

### Community 47 - "frontend"
Cohesion: 0.28
Nodes (9): build, context, dockerfile, build, container_name, depends_on, ports, frontend (+1 more)

### Community 48 - "backend-functional"
Cohesion: 0.22
Nodes (9): name, needs, runs-on, services, backend-functional, image, options, ports (+1 more)

### Community 50 - "services"
Cohesion: 0.25
Nodes (7): container_name, image, ports, services, redis, volumes, postgres_data

### Community 51 - "redact_url"
Cohesion: 0.43
Nodes (3): redact_url(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

### Community 53 - "backend"
Cohesion: 0.33
Nodes (7): container_name, env_file, ports, path, required, backend, env_file

### Community 54 - "rabbitmq"
Cohesion: 0.29
Nodes (7): RABBITMQ_DEFAULT_PASS, RABBITMQ_DEFAULT_USER, container_name, environment, image, ports, rabbitmq

### Community 55 - "healthcheck"
Cohesion: 0.57
Nodes (7): interval, retries, test, timeout, healthcheck, healthcheck, healthcheck

### Community 56 - "frontend"
Cohesion: 0.29
Nodes (7): defaults, run, defaults, name, runs-on, frontend, working-directory

### Community 58 - "LLMUnavailableError"
Cohesion: 0.40
Nodes (3): LLMUnavailableError, test_llm_failure_returns_friendly_error(), _fail()

### Community 59 - "FakeClient"
Cohesion: 0.33
Nodes (3): FakeClient, use_client(), _use()

### Community 60 - "env"
Cohesion: 0.33
Nodes (6): env, DATABASE_URL, JWT_SECRET_KEY, RABBITMQ_URL, REDIS_URL, RUN_FUNCTIONAL_TESTS

### Community 61 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

## Knowledge Gaps
- **14 isolated node(s):** `case-compass-backend`, `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `/src/main.tsx Module Entry (#root mount)`, `Learn Mode (flashcards, topic summaries)`, `Chunk Metadata (user_id, case_id, document_id, permissions, tags, source)` (+9 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 332 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **24 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `Migrations & Document Routes` to `Auth & JWT Dependencies`, `search.py`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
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
}`, `/src/main.tsx Module Entry (#root mount)` to the rest of the system?**
  _14 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend API & Redux` be split into smaller, more focused modules?**
  _Cohesion score 0.05005107252298264 - nodes in this community are weakly interconnected._
- **Why does `RabbitMQClient` connect `RabbitMQ Client` to `rabbitmq.py`?**
  _High betweenness centrality (0.013) - this node is a cross-community bridge._
- **Should `Migrations & Document Routes` be split into smaller, more focused modules?**
  _Cohesion score 0.06993006993006994 - nodes in this community are weakly interconnected._
- **Should `Auth & JWT Dependencies` be split into smaller, more focused modules?**
  _Cohesion score 0.08771929824561403 - nodes in this community are weakly interconnected._