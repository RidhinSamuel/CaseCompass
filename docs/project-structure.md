# Project structure

Section 14 of the former single-file README.

## 14. Project structure

```
CaseCompass/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app: CORS, security headers, error handler, routers, RabbitMQ lifespan
│   │   ├── api/
│   │   │   ├── deps.py            # get_current_user (Bearer header or cookie → User, CSRF check)
│   │   │   └── routes/            # auth.py, documents.py, cases.py, search.py, system.py, health.py
│   │   ├── core/                  # config.py (settings), security.py (bcrypt, PyJWT), csrf.py, rate_limit.py, redis_client.py, keyed_lock.py, text_safety.py, observability.py, logging.py
│   │   ├── db/                    # base.py (declarative base, timestamps), session.py (engine, get_db)
│   │   ├── models/                # user.py, refresh_token.py, document.py, chunk.py
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── core/chunk_meta.py     # allowed `permissions` / `source` values (CC-034)
│   │   ├── services/              # auth_tokens (refresh tokens), pdf_extract, pdf_isolation + pdf_worker (killable PDF reader process), chunker, embeddings, hybrid_search, fusion, reranker, rag, answer_check, cache + question_guard + docs_version (Redis query cache), pdf_fairshare
│   │   ├── queue/rabbitmq.py      # aio-pika publish/consume client (retry queue, DLQ, graceful stop)
│   │   └── workers/               # ingest_worker.py, requeue.py (stuck-document sweeper), ingest_meta.py, heartbeat.py, metrics_server.py
│   ├── alembic/                   # migrations 0001_initial, 0002 HNSW, 0003 BM25 columns, 0004 unique chunk index, 0005 refresh tokens, 0006 users.docs_version, 0007 chunk metadata
│   ├── eval/                      # retrieval evaluation: dataset (13 judgments, 150 questions, frozen dev/test split), harness (ingest, run, report, tune, guard), results and the tuning ledger
│   ├── tests/{smoke,unit,functional,security,live}/   # live = real Gemini, only with -m live
│   ├── pyproject.toml, uv.lock
│   └── Dockerfile                 # multi-stage, embedding + re-ranker models baked in, non-root
├── frontend/
│   ├── src/
│   │   ├── api/apiSlice.ts        # RTK Query endpoints
│   │   ├── app/                   # Redux store + typed hooks
│   │   ├── features/{authSlice,themeSlice}.ts
│   │   ├── components/            # Navbar (sidebar / top bar), StatusBadge, ThemeToggle
│   │   └── pages/                 # Login, Register, Dashboard, Documents, CaseDetail, Search, Settings
│   ├── eslint.config.js           # ESLint flat config (typescript-eslint, react-hooks)
│   ├── tests/                     # Vitest + Testing Library
│   ├── nginx.conf, security-headers.conf, Dockerfile
│   └── vite.config.ts
├── docs/
│   ├── overview.md, architecture.md, ai-ml-pipeline.md, data-model.md, api-reference.md, security.md,
│   │   evaluation.md, configuration.md, deployment.md, testing-and-ci.md, project-structure.md,
│   │   known-limitations.md             # the pages the README links to (the former single-file README)
│   ├── REQUIREMENTS.md, TICKET_BOARD.md, SESSION_HANDOFF.md, GLOSSARY.md, eval_question_review.md
│   ├── test-evidence/                     # screenshots and logs per batch (index: README.md)
│   ├── CaseCompass_Walkthrough.mp4        # narrated video walkthrough
│   ├── CaseCompass_Project_Overview.pdf   # project walkthrough with screenshots
│   ├── metrics/                           # agent token/time dashboard (dashboard.html), metrics.json, tests_latest.json
│   └── screenshots/
├── samples/                       # fictional judgment for testing
├── graphify-out/                  # generated code knowledge graph (navigation aid)
├── .github/workflows/ci.yml
├── ci/                            # CI helpers: api_smoke.sh (incl. the cache-hit check), nginx_test.sh (incl. /metrics is 404), fake_llm.py, pip_audit_gate.py (`--require` for the eval extra) + pip_audit_waivers.json, eval_smoke_check.py (checks the `eval-smoke` job's result files)
├── scripts/
│   ├── e2e.sh, e2e.py             # Docker-free end-to-end against a stub LLM (CI job e2e-mock); --live uses the real LLM
│   ├── make_dev_cert.sh, tls_bootstrap.sh, cert_expiry_check.py   # TLS for docker-compose.prod.yml
│   └── build_metrics.py           # builds docs/metrics/metrics.json and dashboard.html from a session transcript and the GitHub Actions API
├── e2e/                           # Playwright browser tests (run in CI against the compose stack): journey.spec.ts, tls.spec.ts, helpers.ts (logOut), logout-loop.spec.ts (manual diagnostic, needs E2E_LOOP)
├── docker-compose.yml             # local dev stack (DEV ONLY ports and credentials)
├── docker-compose.ci.yml          # CI overlay: fake LLM, rate limits off
├── docker-compose.prod.yml        # production stack with HTTPS (nginx + certbot); prod-ci overlay: docker-compose.prod-ci.yml; template: prod.env.example
└── .env.example
```

### Development observability dashboard

`docs/metrics/dashboard.html` (open it in a browser, no server needed) shows how the AI agents that built this project spent tokens and time: per work item (developer vs tester vs rework), every agent run (sortable), CI pass/fail by branch, the latest automated test counts, and the main session's token use. Regenerate it with `python3 scripts/build_metrics.py --transcript <session>.jsonl` (needs `gh` for the CI runs). Limits: the harness reports one combined token number per agent (no input/output split, no price); agents resumed after a rate limit show only their last report; the test counts in `docs/metrics/tests_latest.json` are copied by hand from the last independent retest, not measured by the script.

