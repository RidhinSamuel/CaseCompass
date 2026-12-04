# Graph Report - CaseCompass  (2026-12-04)

## Corpus Check
- Corpus is ~15,286 words - fits in a single context window. You may not need a graph.

## Summary
- 660 nodes · 1156 edges · 37 communities (18 shown, 19 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 57 edges (avg confidence: 0.92)
- Token cost: 90,018 input · 0 output

## Community Hubs (Navigation)
- Frontend API & Redux
- Backend App Bootstrap
- Migrations & Document Routes
- Auth & JWT Dependencies
- CI Workflow
- Search & DB Session
- Frontend Dev Tooling
- Docker Compose Infra
- Settings & Config
- Compose Service Builds
- Embeddings
- Product Docs & Plans
- Health Checks
- Document Action Tests
- TypeScript Config
- Upload Route Tests
- PDF Extraction
- CI Service Containers
- RabbitMQ Client
- Vite Env Types
- Graphify Tooling Docs
- Favicon
- API Hook Exports
- Backend Project Meta
- Roadmap
- Testing Tiers

## God Nodes (most connected - your core abstractions)
1. `User` - 21 edges
2. `compilerOptions` - 18 edges
3. `Settings` - 14 edges
4. `Document` - 14 edges
5. `App()` - 13 edges
6. `get_current_user()` - 11 edges
7. `upload_document()` - 11 edges
8. `answer_question()` - 11 edges
9. `react` - 11 edges
10. `Base` - 10 edges

## Surprising Connections (you probably didn't know these)
- `Meera Raghavan v. Coastline Builders (fictional test judgment)` --conceptually_related_to--> `PDF Upload via PyMuPDF (POST /api/documents/upload)`  [INFERRED]
  samples/Meera_Raghavan_v_Coastline_Builders.pdf → README.md
- `Frontend index.html App Shell` --implements--> `React 19 + Vite + Redux Toolkit Frontend`  [INFERRED]
  frontend/index.html → README.md
- `get_current_user()` --uses--> `User`  [INFERRED]
  backend/app/api/deps.py → backend/app/models/user.py
- `register()` --uses--> `User`  [INFERRED]
  backend/app/api/routes/auth.py → backend/app/models/user.py
- `login()` --uses--> `User`  [INFERRED]
  backend/app/api/routes/auth.py → backend/app/models/user.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Case Compass Upload/Ingest/Query Pipeline** — readme_fastapi_api, readme_rabbitmq, readme_ingestion_workers, readme_postgresql_pgvector, readme_redis_cache, readme_langchain_hf_models [EXTRACTED 1.00]
- **User-Scoped Retrieval Isolation** — readme_user_scoped_rag, plancasecompass_prompt_chunk_metadata, plancasecompass_prompt_isolation_verification, readme_hybrid_search [INFERRED 0.85]

## Communities (37 total, 19 thin omitted)

### Community 0 - "Frontend API & Redux"
Cohesion: 0.06
Nodes (45): dependencies, lucide-react@^0.344.0, react@^18.2.0, react-dom@^18.2.0, react-redux@^9.1.0, react-router-dom@^6.22.0, @reduxjs/toolkit@^2.2.0, apiSlice (+37 more)

### Community 1 - "Backend App Bootstrap"
Cohesion: 0.06
Nodes (15): redact_url(), setup_logging(), create_app(), lifespan(), chunk_text(), _handle_message(), main(), _process_document() (+7 more)

### Community 2 - "Migrations & Document Routes"
Cohesion: 0.08
Nodes (15): upgrade(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _queue(), retry_document() (+7 more)

### Community 3 - "Auth & JWT Dependencies"
Cohesion: 0.08
Nodes (15): get_current_user(), login(), me(), register(), create_access_token(), decode_access_token(), hash_password(), verify_password() (+7 more)

### Community 4 - "CI Workflow"
Cohesion: 0.06
Nodes (42): defaults, name, runs-on, steps, defaults, env, name, needs (+34 more)

### Community 5 - "Search & DB Session"
Cohesion: 0.09
Nodes (11): search(), get_db(), DocumentCreate, DocumentRead, SearchHit, SearchRequest, SearchResponse, hybrid_search() (+3 more)

### Community 6 - "Frontend Dev Tooling"
Cohesion: 0.07
Nodes (34): devDependencies, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0, @types/node@^20.11.0, @types/react@^18.2.55, @types/react-dom@^18.2.19, typescript@^5.2.2 (+26 more)

### Community 7 - "Docker Compose Infra"
Cohesion: 0.07
Nodes (34): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, RABBITMQ_DEFAULT_PASS, RABBITMQ_DEFAULT_USER, container_name, depends_on, ports (+26 more)

### Community 8 - "Settings & Config"
Cohesion: 0.10
Nodes (11): get_settings(), Settings, test_register_login_me(), test_cors_origins_accepts_comma_separated(), test_cors_origins_accepts_json_list(), test_production_accepts_safe_config(), test_production_rejects_debug(), test_production_rejects_weak_jwt_secret() (+3 more)

### Community 9 - "Compose Service Builds"
Cohesion: 0.08
Nodes (33): build, container_name, depends_on, env_file, environment, ports, context, dockerfile (+25 more)

### Community 10 - "Embeddings"
Cohesion: 0.08
Nodes (11): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, _clear_cache(), _FakeEmbedder (+3 more)

### Community 11 - "Product Docs & Plans"
Cohesion: 0.08
Nodes (26): Teacher Agent, Frontend index.html App Shell, /src/main.tsx Module Entry (#root mount), Learn Mode (flashcards, topic summaries), MediQuery Navigator, Medical User-Scoped RAG with Shared Research Groups, Case Compass Build Plan, Chunk Metadata (user_id, case_id, document_id, permissions, tags, source) (+18 more)

### Community 12 - "Health Checks"
Cohesion: 0.11
Nodes (9): health(), ready(), _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint() (+1 more)

### Community 13 - "Document Action Tests"
Cohesion: 0.12
Nodes (9): _doc(), FakeDb, setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_retry_failed_document_requeues(), test_retry_non_failed_document_is_409() (+1 more)

### Community 14 - "TypeScript Config"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 15 - "Upload Route Tests"
Cohesion: 0.20
Nodes (8): FakeDb, _pdf(), test_upload_blank_pdf(), test_upload_non_pdf_content(), test_upload_too_large(), test_upload_valid_pdf(), test_upload_wrong_extension(), upload()

### Community 16 - "PDF Extraction"
Cohesion: 0.28
Nodes (6): extract_pdf_text(), PdfExtractionError, _make_pdf(), test_blank_pdf_raises(), test_extracts_text_and_page_count(), test_random_bytes_raise()

### Community 17 - "CI Service Containers"
Cohesion: 0.15
Nodes (13): services, POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports (+5 more)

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
}`, `Graphify Knowledge Graph`, `Upload -> Ingest -> Query Data Flow`, `Redis Cache / Sessions` (+9 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 293 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `Migrations & Document Routes` to `Auth & JWT Dependencies`, `Search & DB Session`?**
  _High betweenness centrality (0.015) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `User` (e.g. with `get_current_user()` and `login()`) actually correct?**
  _`User` has 13 INFERRED edges - model-reasoned connections that need verification._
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
}`, `Graphify Knowledge Graph` to the rest of the system?**
  _14 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend API & Redux` be split into smaller, more focused modules?**
  _Cohesion score 0.06219918548685672 - nodes in this community are weakly interconnected._
- **Why does `RabbitMQClient` connect `RabbitMQ Client` to `Backend App Bootstrap`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `Settings` (e.g. with `test_cors_origins_accepts_comma_separated()` and `test_cors_origins_accepts_json_list()`) actually correct?**
  _`Settings` has 6 INFERRED edges - model-reasoned connections that need verification._
- **Should `Backend App Bootstrap` be split into smaller, more focused modules?**
  _Cohesion score 0.05565638233514821 - nodes in this community are weakly interconnected._