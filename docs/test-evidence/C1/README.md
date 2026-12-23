# C1 evidence: chunk `permissions`, `tags`, `source` (CC-034)

Physical run in a real browser (Playwright, pre-installed Chromium, trace off), script
`playwright_run.js`. Stack: FastAPI (uvicorn) on a fresh Postgres 16 + pgvector database migrated to
`0007_chunk_metadata`, the Vite dev server proxying `/api`, and `ci/fake_llm.py` as the LLM (so the answer text
is a fixed sentence; retrieval and the hits are real, with the real embedder and re-ranker). No RabbitMQ was
running, so the three pending documents were ingested by calling the worker function
`process_document` once (the same code the worker runs). A new user was registered through the form.
Screenshots are JPEG, 1280 px wide (the mobile one 390 px).

| File | What it shows |
|---|---|
| `01-documents-tag-input.jpg` | Tag chips `lease`, `roof repair` (typed with Enter and comma, `temp` removed with its x button), and the announced error for a 41-character tag |
| `02-documents-list-badges-tags.jpg` | Documents list after ingestion: source badge `PDF upload` / `Pasted text` and the tags of each document (the untagged memo has a badge and no tags) |
| `03-case-detail-badges-tags.jpg` | Case detail: badges and tags in the documents table, the upload form with a tag input |
| `04-case-search-hits.jpg` | Case search result: each cited passage with source badge and tags |
| `05-search-page-hits.jpg` | AI Search page hits with source badge and tags |
| `06-documents-light.jpg` | Documents page, light theme |
| `07-documents-mobile.jpg` | Documents page at 390 px (no horizontal scroll) |

Checks asserted by the script (16 of 16 passed): chips lower-cased and removable; over-long tag shows an alert;
chips cleared after submit; badge counts (1 PDF upload, 2 Pasted text) and tag lists on Documents and Case
detail; tag input on the case upload form; and, through the logged-in browser session against `/api/search`:
no filter sees all 3 documents, `tags: ["LEASE"]` returns only the lease note, `tags: ["appeal","nothing"]` (any-of)
only the PDF, an unknown tag returns no hits, `source: "upload"` only the PDF, every hit has `source` and `tags`,
`source: "email"` gives `422`.

Not covered by screenshots: the Search page has no tag or source filter control (API only); the real Gemini
model was not called (fake LLM).

Retrieval parity (not a screenshot): V4 on the dev split, 46 answerable questions, on a copy of the evaluation
database (376 chunks) before and after `alembic upgrade head` to `0007`: precision 0.2000, recall 0.7609,
hit@5 0.8261, MRR 0.6106, nDCG 0.6533 both times, equal to the dev subset of the committed
`backend/eval/results/v4.json`; the top-10 chunk ids were identical for all 50 dev questions.
