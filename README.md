# Case Compass

> Ask plain-English questions about your own legal documents and get answers grounded in, and cited from, those documents only.

[![CI](https://github.com/RidhinSamuel/CaseCompass/actions/workflows/ci.yml/badge.svg)](https://github.com/RidhinSamuel/CaseCompass/actions)
![Python](https://img.shields.io/badge/python-3.11+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)
![React](https://img.shields.io/badge/react-18-61dafb)
![Postgres](https://img.shields.io/badge/postgres-16%20%2B%20pgvector-336791)

**Video walkthrough (2:49, narrated):** [`docs/CaseCompass_Walkthrough.mp4`](docs/CaseCompass_Walkthrough.mp4)  
**Project walkthrough (PDF with screenshots):** [`docs/CaseCompass_Project_Overview.pdf`](docs/CaseCompass_Project_Overview.pdf)

![Search answer](docs/screenshots/05-search-answer.jpg)

This page is the short version in STAR form (Situation, Task, Action, Result). Every topic has its own page under `docs/`; the table at the end links to all of them. The former single-file README was split into those pages without removing facts, and the old section numbers are kept inside them (for example "architecture section 5").

## Situation

Legal work is document-heavy: one matter can involve dozens of long judgments, pleadings and contracts, and the answer to a question ("Was force majeure accepted?", "What interest rate was awarded?") is often one paragraph buried in one of them.

- Keyword search misses paraphrases ("compensation" vs. "interest for the delay").
- A general chatbot answers from its training data, may invent case law, and cannot see the user's private files.
- Pasting files into a chatbot does not scale past a few documents and sends confidential material to a third party every time.

## Task

Build a full-stack Retrieval-Augmented Generation (RAG) app that:

1. searches a user's own documents (PDF or pasted text) by meaning as well as by exact terms;
2. answers only from what it finds and shows the source passages as citations;
3. keeps every user's data isolated;
4. stays responsive when many large files are uploaded at once;
5. proves with a labelled benchmark that the retrieval actually works, instead of assuming it.

## Action

| Concern | What was built (real names) |
|---|---|
| Ingestion | The API stores the document as `pending` and publishes a job to **RabbitMQ**; separate **worker** processes chunk (LangChain `RecursiveCharacterTextSplitter`, 800 characters, 120 overlap) and embed with `all-MiniLM-L6-v2` (384-dim, `fastembed` on ONNX Runtime). Retries, dead-letter queue, stuck-document sweeper. PDFs are parsed with PyMuPDF in a separate killable process. |
| Retrieval | One SQL statement runs dense search (**pgvector** HNSW, cosine, top 50) and keyword search (**Okapi BM25 computed in plain SQL**, not a Postgres extension, top 50). The two lists are merged with **Reciprocal Rank Fusion (k = 60)**, the top 30 are re-ranked by the **`Xenova/ms-marco-MiniLM-L-6-v2` cross-encoder**, and the best 5 are returned. |
| Answering | Google **Gemini** through its OpenAI-compatible API (any compatible endpoint works, including a local model). The prompt restricts it to the retrieved passages; retrieved text is fenced and escaped as untrusted data; `check_answer` replaces an answer that cites no real passage or states a figure or date that no cited passage states. |
| Isolation and security | `user_id` is copied onto every chunk and every retrieval query filters on it in SQL; other users' documents return `404`. bcrypt passwords, PyJWT access tokens in httpOnly cookies, rotating refresh tokens, CSRF origin check, rate limits (optionally shared through **Redis**, which also provides an optional answer cache), security headers, production start-up guard. |
| Delivery | React 19 + TypeScript + Redux Toolkit frontend, nginx, Docker Compose for development and a separate `docker-compose.prod.yml` with HTTPS (nginx + certbot), GitHub Actions CI with 13 jobs. |

## Result

**Retrieval quality**, held-out test split (91 answerable questions of the 100 test questions; 150 questions in total, dev 50 / test 100; 13 judgments, 376 chunks), recorded 2026-12-12 in `backend/eval/results/summary_test.md`. V0 is the original search (cosine plus `ts_rank_cd`, which is not BM25); V4 is what the app runs.

| Variant | Context precision | Context recall | Hit@5 | MRR@10 |
|---|---|---|---|---|
| V0 original | 0.154 | 0.588 | 0.670 | 0.474 |
| V4 RRF + re-rank (shipped) | 0.198 | 0.742 | 0.791 | 0.610 |

All four differences have 95% paired-bootstrap intervals that exclude zero. Tuning on the dev split (32 trials) found no defensible gain, so the defaults are unchanged. The questions were written by AI agents and checked by an agent audit; the human review (CC-112) is still pending. The owner's target of recall 0.85 and hit@5 0.90 is **not reached** (dev baseline 0.761 and 0.826). Variants V1 to V5, intervals and caveats: [evaluation](docs/evaluation.md).

**Tests**, re-run on 2026-12-22 on the commit of this README (Python 3.11.15 via `uv run`, Node 22):

| Suite | Result |
|---|---|
| Backend smoke (`pytest -m smoke`) | 9 passed |
| Backend unit (`pytest -m unit --cov=app`) | 1105 passed, 3 skipped (1101 before the 4 new docs-link tests); line coverage 92% |
| Backend security, without a database (`pytest -m security`) | 80 passed, 191 skipped (the skipped ones need Postgres) |
| Backend functional and database-backed security tests | not re-run in this environment (no Postgres here); they run in the CI `functional` job |
| Frontend (`npx vitest run`) | 138 passed in 22 files; line coverage 97.2% |
| ESLint, `tsc --noEmit`, `ruff check app tests eval alembic ../ci` | clean |

Details, the per-tier history and what each CI job does: [testing and CI](docs/testing-and-ci.md). Other recorded results: live Gemini suite 12 of 12 passed in the D1 batch (it has 16 tests now), 0 of 10 prompt-injection documents obeyed on the final prompt, and a real-browser click-through of the whole app with screenshots under [`docs/test-evidence/`](docs/test-evidence/README.md).

**Not done or not verified** (full list: [known limitations](docs/known-limitations.md)): no OCR (scanned pages are detected and reported, not read); no real Let's Encrypt issuance was ever run; behaviour against a real broker is covered by 6 integration tests but a container restart was not verified; answer-level metrics (faithfulness, relevancy) were not run; the single final test-split run (CC-115) is not built.

## Quick start

Requirements: Docker with Compose v2.

```bash
git clone https://github.com/RidhinSamuel/CaseCompass.git
cd CaseCompass
cp .env.example backend/.env      # set GEMINI_API_KEY and JWT_SECRET_KEY (the example has APP_ENV=production)
docker compose up --build         # migrations run automatically
```

Web app http://localhost:5173, API docs http://localhost:8000/docs. This compose file is for local development and CI only. Local development without Docker, a fully offline setup with an open-source LLM, Neon and the production HTTPS stack are in [deployment](docs/deployment.md). A sample document is in [`samples/`](samples/Meera_Raghavan_v_Coastline_Builders.pdf).

## Read more

| Topic | Page |
|---|---|
| What it is, the problem, the approach, screenshots | [overview](docs/overview.md) |
| Architecture (upload, ingestion, query paths; queue; Redis cache and limits) and the frontend | [architecture](docs/architecture.md) |
| AI/ML retrieval pipeline: extraction, chunking, embeddings, hybrid retrieval, answer generation | [ai-ml-pipeline](docs/ai-ml-pipeline.md) |
| Data model and migrations | [data-model](docs/data-model.md) |
| API reference | [api-reference](docs/api-reference.md) |
| Security and privacy | [security](docs/security.md) |
| Evaluation: benchmark versions V0 to V5, 150 questions, dev 50 / test 100 | [evaluation](docs/evaluation.md) |
| Configuration reference: every environment variable | [configuration](docs/configuration.md) |
| Deployment: Docker, local development, Neon, offline LLM, production HTTPS, observability | [deployment](docs/deployment.md) |
| Testing and CI: test tiers, counts, coverage, every CI job | [testing-and-ci](docs/testing-and-ci.md) |
| Project structure | [project-structure](docs/project-structure.md) |
| Known limitations, improvement ideas and open defects | [known-limitations](docs/known-limitations.md) |
| Requirements, tickets and defect tables | [REQUIREMENTS](docs/REQUIREMENTS.md), [TICKET_BOARD](docs/TICKET_BOARD.md) |
| Test evidence (screenshots and logs per batch) | [test-evidence](docs/test-evidence/README.md) |
| Evaluation harness | [backend/eval](backend/eval/README.md) |

## License

MIT (as declared in `backend/pyproject.toml`). PyMuPDF is AGPL-3.0: fine for open-source and personal use; closed-source commercial use needs an Artifex licence or a switch to `pypdf`.
