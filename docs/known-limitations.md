# Known limitations and what I would improve

Section 15 of the former single-file README, plus the open defects.

## 15. Known limitations and what I'd improve

**Chunk metadata**
- **Tags and source (CC-034):** tags can be set only when a document is created (there is no edit endpoint), the search tag and source filters exist in the API but the Search page has no control for them yet, and `permissions` has the single value `private`: no sharing between users exists. Migration `0007` rewrites the chunks of PDF documents once to set `source`, which is slow on a very large table.

**PDF reader under a flood (T-R4-7)**
- The PDF express lane's 8 s box is wall-clock, so CPU contention shortens what a file can do in it. An honest file that needs 4 to 5 s of reader time alone on a 4-core box is not reliable at 8 to 16 flooding addresses (it is stopped at the box or at a quantum and the user must upload again); a 100-page text PDF of about 2 to 3 s is served at 3 to 64 flooding addresses (see `docs/test-evidence/D8/README.md`). Details: `docs/ai-ml-pipeline.md`.

**Evaluation**
- Have a person review all 150 evaluation questions (today only spot-checked), and grow the corpus beyond 376 chunks. One dev question (cap_08-q10) cites the same evidence passage as a test question.
- Add answer-level metrics (faithfulness, answer relevancy) with an LLM judge from a different model family than the generator, and run the full retrieval evaluation in CI (only a 3-document dev-split smoke runs there today).

**Dependencies**
- Pillow has an advisory with no fixed release (CVE-2026-137940). The API and worker image do not install it any more (D15 removed `fastembed`, which needed it), but the `eval` extra still gets it through `ragas`, so one waiver stays in `ci/pip_audit_waivers.json` until 2027-01-22 (the date you approved; an extension is the owner's decision). Dropping or replacing `ragas` would remove it.
- The ONNX embedder and cross-encoder (`app/services/onnx_models.py`) support the two default models and any Hugging Face repo that ships `onnx/model.onnx` with mean pooling (embedder) or one logit (re-ranker); other fastembed model families (prefixes, CLS pooling, sparse or image models) are not supported.

**Retrieval quality** (each would be measured with the harness before adopting)
- Chunk judgments and statutes by their structure (numbered paragraphs, sections) and store paragraph/page numbers for precise citations.
- Try a legal-domain or larger embedding model, and a larger or legal-tuned re-ranker.
- Keep BM25 term statistics in their own tables once a user has tens of thousands of chunks (today they are computed per query).

**Performance and robustness**
- Observability gaps (CC-104): `/metrics` counters are per process (the API and the worker each expose their own) and unauthenticated, no tracing, and `/ready` reports the broker from local connection state only.
- Redis: add `requirepass`/TLS to a production Redis (the dev compose has none), keep per-user cache memory bounded across cases (per-user entries are bounded only by TTL and Redis's LRU, not by count), and make semantic reuse worth switching on: it is off by default (T-B1-1) and, with the wording guard, reuses few real rewordings while still letting through wrong pairs that differ in a stop word or a symbol (T-B1-10), so a real gain needs a check that understands meaning (for example a cross-encoder or a small LLM comparing the two questions) and its own measurement against the tester's pairs.
- The PDF reader's express-lane box (`PDF_EXTRACT_EXPRESS_SECONDS`) is wall-clock time, so under CPU contention an honest slow PDF can be stopped with `503` and a flood from many addresses can still delay it (T-D8-3, T-R3-7 f, T-R4-7 a).
- Search and auth rate limits and (since D4) the PDF reader's reader-time usage are shared through Redis when it is configured; the PDF reader's slots, the per-user and per-IP parse caps (`PDF_EXTRACT_MAX_PER_USER`, `PDF_EXTRACT_MAX_PER_IP`) and the express-lane turns are still counted per API process. The many-address starvation of T-A3-14 is addressed by the global fair share of reader time ([architecture section 5](architecture.md)); an upload rate limit in front of the parser was not needed and is not implemented.
- Move blocking DB calls out of `async` routes. (Idempotent ingestion, re-queueing of stuck documents and retry/dead-lettering are built, see [Ingestion reliability](architecture.md#ingestion-reliability); still open: verify them against a real broker in CI, and consume or alert on the dead-letter queue.)

**Features**
- OCR for scanned pages (today they are detected and reported, not read); store page numbers on chunks so citations can say "page 34"; DOCX support; streaming answers; shared public-law corpus alongside private documents; team workspaces.

**Open items and defect status** (source of truth: [REQUIREMENTS](REQUIREMENTS.md) and [TICKET_BOARD](TICKET_BOARD.md); read on 2026-12-22)
- No defect row in `docs/REQUIREMENTS.md` is recorded as unfixed. Many are recorded as "Fixed (retest not yet done)": the developer fixed them and an independent retest is pending. Rows without a later "Retested ok" row: T-A8-3, T-A8-6, T-A8-7, N6, T-R1-1, T-D7-1, T-A1c-1, T-A1c-2, T-A3-14, T-B2-7, T-B2-8, T-B1-6, T-B1-10, T-B1-11, T-C1-1, T-A6-1 to T-A6-4, T-D8-1 to T-D8-4, T-D9-1 to T-D9-10, T-R2-1 to T-R2-5, T-U1-1 to T-U1-4, T-U1-6, T-U1-7.
- Tickets not finished: CC-115 (the single final test-split measurement) is not built; CC-112 (human review of the 150 evaluation questions) is agent-reviewed and waits for the owner; CC-044, CC-093, CC-100 and CC-101 are partial (the ticket texts say what is missing). The board file may lag the ticket file; check both.
- Never verified: a real Let's Encrypt issuance and renewal; behaviour of the worker's shutdown and redelivery inside containers; the backend image in a real 2 GB container; answer quality of the live LLM beyond the small recorded samples.
