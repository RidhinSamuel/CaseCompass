# Graph Report - CaseCompass  (2026-12-20)

## Corpus Check
- 140 files · ~93,312 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 24 file(s) not represented in the graph (top: .jsonl 13, (none) 6, .example 1)

## Summary
- 1015 nodes · 1804 edges · 76 communities (55 shown, 21 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 86 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 25
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 31
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 38
- Community 39
- Community 40
- Community 41
- Community 42
- Community 43
- Community 44
- Community 45
- Community 46
- Community 47
- Community 48
- Community 49
- Community 50
- Community 51
- Community 52
- Community 53
- Community 54
- Community 55
- Community 56
- Community 57
- Community 58
- Community 59
- Community 61
- Community 62
- Community 74
- Community 75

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
- `Okapi BM25 in SQL` --semantically_similar_to--> `Okapi BM25 in SQL`  [INFERRED] [semantically similar]
  docs/pdf-source/overview.html → README.md
- `Retrieval stage: dense + BM25, RRF, cross-encoder` --semantically_similar_to--> `Hybrid retrieval (hybrid_search.py)`  [INFERRED] [semantically similar]
  docs/pdf-source/overview.html → README.md
- `RAGAS before/after table` --semantically_similar_to--> `RAGAS retrieval evaluation (V0-V5)`  [INFERRED] [semantically similar]
  docs/pdf-source/overview.html → README.md
- `Architecture: React, FastAPI, RabbitMQ, workers, Postgres, Gemini` --semantically_similar_to--> `RabbitMQ ingest queue`  [INFERRED] [semantically similar]
  docs/pdf-source/overview.html → README.md
- `Privacy via user_id filter` --semantically_similar_to--> `Per-user isolation (user_id filter)`  [INFERRED] [semantically similar]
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

## Communities (76 total, 21 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.05
Nodes (24): upgrade(), create_document(), delete_document(), get_document(), _get_owned(), list_documents(), _queue(), retry_document() (+16 more)

### Community 1 - "Community 1"
Cohesion: 0.06
Nodes (33): _enforce_search_limits(), _retry_headers(), search(), DocumentCreate, DocumentRead, ExtractionReport, SearchHit, SearchRequest (+25 more)

### Community 2 - "Community 2"
Cohesion: 0.08
Nodes (27): rrf(), apply_rerank(), fuse(), hybrid_search(), retrieve_candidates(), RetrievedChunk, _model(), rerank() (+19 more)

### Community 3 - "Community 3"
Cohesion: 0.07
Nodes (19): attach_references(), chunk_spans(), database_url(), load_corpus(), load_questions(), norm(), Question, split_of() (+11 more)

### Community 4 - "Community 4"
Cohesion: 0.08
Nodes (15): get_current_user(), login(), me(), register(), create_access_token(), decode_access_token(), hash_password(), verify_password() (+7 more)

### Community 5 - "Community 5"
Cohesion: 0.10
Nodes (12): get_settings(), Settings, test_register_login_me(), test_cors_origins_accepts_comma_separated(), test_cors_origins_accepts_json_list(), test_database_url_uses_psycopg_driver(), test_production_accepts_safe_config(), test_production_rejects_debug() (+4 more)

### Community 6 - "Community 6"
Cohesion: 0.15
Nodes (14): App(), useAppDispatch(), useAppSelector, ProtectedRoute(), Navbar(), User, Dashboard(), Login() (+6 more)

### Community 7 - "Community 7"
Cohesion: 0.09
Nodes (11): embed_query(), embed_texts(), _Embedder, _get_model(), _hf_embedder(), _LocalEmbedder, _clear_cache(), _FakeEmbedder (+3 more)

### Community 8 - "Community 8"
Cohesion: 0.09
Nodes (27): devDependencies, happy-dom@^15.11.0, @testing-library/dom@^10.4.0, @testing-library/react@^16.0.0, @types/node@^20.11.0, @types/react@^18.2.55, @types/react-dom@^18.2.19, typescript@^5.2.2 (+19 more)

### Community 9 - "Community 9"
Cohesion: 0.11
Nodes (7): SlidingWindowLimiter, FakeClock, test_allows_up_to_limit_then_blocks(), test_keys_are_independent(), test_rejected_hits_are_not_counted(), test_window_slides(), test_zero_limit_disables()

### Community 10 - "Community 10"
Cohesion: 0.15
Nodes (14): extract_pdf_text(), ExtractionReport, _image_coverage(), PdfExtractionError, _make_pdf(), _scan_pixmap(), test_blank_and_photo_pages_are_reported(), test_blank_pdf_raises() (+6 more)

### Community 11 - "Community 11"
Cohesion: 0.13
Nodes (9): _doc(), FakeDb, setup(), _with(), test_delete_other_users_document_is_404(), test_delete_own_document(), test_retry_failed_document_requeues(), test_retry_non_failed_document_is_409() (+1 more)

### Community 12 - "Community 12"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, baseUrl, isolatedModules, jsx, lib, module, moduleResolution (+11 more)

### Community 13 - "Community 13"
Cohesion: 0.16
Nodes (9): FakeDb, _pdf(), test_upload_blank_pdf(), test_upload_non_pdf_content(), test_upload_partly_scanned_pdf_reports_skipped_pages(), test_upload_too_large(), test_upload_valid_pdf(), test_upload_wrong_extension() (+1 more)

### Community 14 - "Community 14"
Cohesion: 0.15
Nodes (14): dependencies, lucide-react@^0.344.0, react@^18.2.0, react-dom@^18.2.0, react-redux@^9.1.0, react-router-dom@^6.22.0, @reduxjs/toolkit@^2.2.0, apiSlice (+6 more)

### Community 15 - "Community 15"
Cohesion: 0.16
Nodes (7): _DownEngine, _FakeConn, _HealthyEngine, test_health_endpoint(), test_openapi_available(), test_ready_endpoint(), test_ready_returns_503_when_db_down()

### Community 16 - "Community 16"
Cohesion: 0.15
Nodes (17): Dashboard Screenshot, AI Research CTA, Asynchronous Vector Chunking, Document Status (READY), Embedded Chunks Card, 384-dim HuggingFace Embeddings, Ingestion Queue Card, Privacy Protection Card (+9 more)

### Community 17 - "Community 17"
Cohesion: 0.17
Nodes (4): create_app(), lifespan(), app(), client()

### Community 18 - "Community 18"
Cohesion: 0.21
Nodes (6): ExtractionReport, Documents(), handleUpload(), formatSize(), describeSkippedPages(), formatPageList()

### Community 19 - "Community 19"
Cohesion: 0.18
Nodes (15): AI Search, Case ID Tag, Document Chunking and Embedding, Delete Document Action, Document Card (Meera Raghavan v. Coastline Builders), Document Ingestion Status Badge (READY), Documents Page Screenshot, Queue Ingestion Job Button (+7 more)

### Community 20 - "Community 20"
Cohesion: 0.21
Nodes (13): AI Search Page Screenshot (AI Judicial Research Assistant), Filter Case ID Dropdown, Force Majeure Clause (COVID-19 delay), Hybrid Vector + Keyword Search, Inline Numbered Citations, Meera Raghavan v. Coastline Builders (fictional test case), Relevance Score Badge, Retrieved Context Chunks List (+5 more)

### Community 22 - "Community 22"
Cohesion: 0.17
Nodes (12): V1 dense only, V3 RRF(dense,BM25), Configuration reference (config.py env vars), Dense search (pgvector cosine, HNSW, top 50), Google Gemini LLM, HNSW_EF_SEARCH 200, Hybrid retrieval (hybrid_search.py), Run offline with Qwen2.5-3B via llama.cpp (+4 more)

### Community 23 - "Community 23"
Cohesion: 0.20
Nodes (12): Architecture: React, FastAPI, RabbitMQ, workers, Postgres, Gemini, Privacy via user_id filter, API reference (/api auth, documents, search, health, ready), Chunker (chunker.py, 800/120 RecursiveCharacterTextSplitter), Embeddings (all-MiniLM-L6-v2, 384-d, fastembed), Ingest worker (ingest_worker.py), Deploying with Neon, PDF extraction (pdf_extract.py, PyMuPDF) (+4 more)

### Community 24 - "Community 24"
Cohesion: 0.17
Nodes (12): Project Overview HTML (source of PDF), Improvements list, Overview sections: problem, approach, architecture, pipeline, walkthrough, measurement, improvements, Automated test tiers, PDF source README, Render overview.html to PDF via Playwright Chromium (render.js), Open items: tuning on dev, spot-check 30 questions, merge approval, Redis leftovers, Test non-idempotence: test_register_login_me 409 if alice exists (+4 more)

### Community 25 - "Community 25"
Cohesion: 0.21
Nodes (12): AI Judicial Research Assistant, AI Search Screen - User Isolation Demo (Second User), Filter Case ID (All My Cases), Query: COVID-19 pandemic excuse for possession delay, Empty Answer (I could not find that in your documents), Hybrid Vector + Keyword Search, Retrieved Context Chunks (0), Second User (logged-in account) (+4 more)

### Community 26 - "Community 26"
Cohesion: 0.24
Nodes (11): CLAUDE.md project instructions, Documentation must match the code, graphify knowledge graph rules, Branch main-9v676o vs main, Hybrid retrieval build: dense 50 + BM25 50 -> RRF k=60 -> rerank 30 -> 5, Session handoff, Migration 0003_bm25_columns.py, Standing rules: docs updated in same commit, approval for architecture changes (+3 more)

### Community 27 - "Community 27"
Cohesion: 0.20
Nodes (11): depends_on, postgres, rabbitmq, redis, condition, condition, condition, worker (+3 more)

### Community 28 - "Community 28"
Cohesion: 0.24
Nodes (11): AI Search Page (AI Judicial Research Assistant), Filter Case ID Dropdown, COVID-19 Force Majeure Possession Delay, Hybrid Vector + Keyword Search, Meera Raghavan v. Coastline Builders, Retrieved Context Chunks List, Search Query Form (Run Search), Synthesized RAG Answer Panel (+3 more)

### Community 29 - "Community 29"
Cohesion: 0.20
Nodes (10): baseQueryWithAuth(), CreateDocumentRequest, Document, LoginRequest, rawBaseQuery, RegisterRequest, SearchHit, SearchRequest (+2 more)

### Community 30 - "Community 30"
Cohesion: 0.29
Nodes (11): steps, steps, steps, name, run, uses, with, cache (+3 more)

### Community 32 - "Community 32"
Cohesion: 0.20
Nodes (10): Caveat: machine-written questions only partly human-checked, CAP corpus (Caselaw Access Project Georgia opinions), Dataset: 13 judgments, 376 chunks, 150 questions, Eval README, Metrics: context_precision, context_recall, hit@5, mrr@10, ndcg@10, Precision ceiling ~0.27, Question types exact/paraphrase/multi_chunk/unanswerable, Relevance: chunk holds >=50% of evidence quote (+2 more)

### Community 33 - "Community 33"
Cohesion: 0.27
Nodes (10): V0 legacy (cosine + ts_rank_cd, frozen legacy.py), V2 BM25 only, V4 RRF + re-rank (shipped), V5 dense + re-rank, Variants V0-V5, Retrieval evaluation summary (test split), Latency: v0 p50 2 ms vs v4 p50 667 ms, Test-split results table: n=91, k=5, paired bootstrap CIs (+2 more)

### Community 34 - "Community 34"
Cohesion: 0.31
Nodes (10): environment, APP_ENV, CORS_ORIGINS, DATABASE_URL, DEBUG, EMBEDDING_CACHE_DIR, JWT_SECRET_KEY, RABBITMQ_URL (+2 more)

### Community 35 - "Community 35"
Cohesion: 0.22
Nodes (10): Document Card with Pages Read (30/60) and PENDING Status, OCR Re-upload Recommendation, Partial Scan Warning Screen (Documents page), Queue Ingestion Job Action, Scanned Pages Warning Banner, Text Layer Detection (scanned page detection), Top Navigation (Dashboard, Documents, AI Search, Settings), Upload Case File Panel (+2 more)

### Community 36 - "Community 36"
Cohesion: 0.20
Nodes (9): defaults, name, runs-on, concurrency, cancel-in-progress, group, jobs, backend-fast (+1 more)

### Community 37 - "Community 37"
Cohesion: 0.24
Nodes (10): Coastline Builders Pvt. Ltd. (respondent), Delay Interest at 9% p.a., Issue: COVID-19 Excusing Possession Delay, Force Majeure Clause 14, High Court of Judicature at Northgate, Meera Raghavan v. Coastline Builders Pvt. Ltd. (fictional judgment), Meera Raghavan (appellant), Order: appeal partly allowed, 12% default interest (+2 more)

### Community 39 - "Community 39"
Cohesion: 0.28
Nodes (9): build, context, dockerfile, build, container_name, depends_on, ports, frontend (+1 more)

### Community 40 - "Community 40"
Cohesion: 0.22
Nodes (9): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, container_name, environment, image, ports, volumes (+1 more)

### Community 41 - "Community 41"
Cohesion: 0.25
Nodes (5): authSlice, AuthState, initialState, initialToken, writeToken()

### Community 42 - "Community 42"
Cohesion: 0.22
Nodes (9): name, needs, runs-on, services, backend-functional, image, options, ports (+1 more)

### Community 43 - "Community 43"
Cohesion: 0.25
Nodes (7): container_name, image, ports, services, redis, volumes, postgres_data

### Community 44 - "Community 44"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, env, image, options, ports, postgres

### Community 45 - "Community 45"
Cohesion: 0.25
Nodes (7): Learn Mode (study/flashcards), MediQuery Navigator (medical RAG project spec), User-Scoped RAG for Medical Documents, Plan: Case Compass RAG Judicial AI Platform, Redis Session/Cache Layer (planned), Plan Verification Steps, Root Python Requirements (FastAPI, aio-pika, langchain, pgvector, torch)

### Community 46 - "Community 46"
Cohesion: 0.43
Nodes (3): redact_url(), test_redact_url_hides_password(), test_redact_url_without_password_is_unchanged()

### Community 47 - "Community 47"
Cohesion: 0.33
Nodes (7): container_name, env_file, ports, path, required, backend, env_file

### Community 48 - "Community 48"
Cohesion: 0.29
Nodes (7): RABBITMQ_DEFAULT_PASS, RABBITMQ_DEFAULT_USER, container_name, environment, image, ports, rabbitmq

### Community 49 - "Community 49"
Cohesion: 0.57
Nodes (7): interval, retries, test, timeout, healthcheck, healthcheck, healthcheck

### Community 50 - "Community 50"
Cohesion: 0.33
Nodes (7): Email/Password Authentication, Judicial Documents, Login Form (email + password, Sign In), CaseCompass Login Page Screenshot, RAG Search, Register Now Link, Top Navbar (CaseCompass logo, Login/Register buttons)

### Community 51 - "Community 51"
Cohesion: 0.33
Nodes (7): CaseCompass Brand, Dark Theme UI Design, Register Page Screenshot, Registration Form (Create Account), Sign In Link, Top Navigation Bar, User-Isolated AI Legal Research

### Community 52 - "Community 52"
Cohesion: 0.29
Nodes (7): scripts, build, dev, lint, preview, test, typecheck

### Community 53 - "Community 53"
Cohesion: 0.29
Nodes (7): defaults, run, defaults, name, runs-on, frontend, working-directory

### Community 54 - "Community 54"
Cohesion: 0.33
Nodes (6): env, DATABASE_URL, JWT_SECRET_KEY, RABBITMQ_URL, REDIS_URL, RUN_FUNCTIONAL_TESTS

### Community 55 - "Community 55"
Cohesion: 0.40
Nodes (5): Okapi BM25 in SQL, RAGAS before/after table, Retrieval stage: dense + BM25, RRF, cross-encoder, Case Compass README, RAGAS retrieval evaluation (V0-V5)

### Community 56 - "Community 56"
Cohesion: 0.40
Nodes (5): Brand Blue #3b82f6, CaseCompass Brand Identity (navigation/guidance metaphor), Compass Dial Ring, CaseCompass Favicon (Compass Logo), Compass Needle (diagonal rhombus)

### Community 57 - "Community 57"
Cohesion: 0.40
Nodes (5): on, pull_request, push, branches, branches

## Ambiguous Edges - Review These
- `Meera Raghavan v. Coastline Builders` → `COVID-19 Force Majeure Possession Delay`  [AMBIGUOUS]
  docs/screenshots/05-search-answer.jpg · relation: conceptually_related_to

## Knowledge Gaps
- **70 isolated node(s):** `case-compass-backend`, `{
  useRegisterUserMutation,
  useLoginUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
}`, `Teacher Agent`, `Frontend HTML Entry (index.html)`, `Learn Mode (study/flashcards)` (+65 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 419 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **21 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `Community 0` to `Community 1`, `Community 4`?**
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
}`, `Teacher Agent` to the rest of the system?**
  _70 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.05209397344228805 - nodes in this community are weakly interconnected._
- **Why does `RabbitMQClient` connect `Community 21` to `Community 31`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `Document` (e.g. with `create_document()` and `get_document()`) actually correct?**
  _`Document` has 7 INFERRED edges - model-reasoned connections that need verification._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Meera Raghavan v. Coastline Builders` and `COVID-19 Force Majeure Possession Delay`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._