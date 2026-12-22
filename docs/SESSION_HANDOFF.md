# Session handoff (for the next development session)

Repo: RidhinSamuel/CaseCompass. Working branch: `main-9v676o`. Default branch `main` (merge needs explicit user approval; still pending).

## Standing rules (also in CLAUDE.md)
- Any code change must update README.md and the affected docs/ page, .env.example, docstrings and the overview PDF in the SAME commit (other AI agents read this repo to coach the owner for interviews). Recorded numbers must come from real runs.
- Run `graphify update .` after code changes.
- No PRs unless asked. Push only to `main-9v676o`. Never send the user's email to external services. Secrets only via request_credential (user declined the Gemini key request; do not ask again unless raised).
- Architecture changes (query rewriting, HyDE, parent-child chunks, semantic chunking, GraphRAG, agentic RAG, LLM judge, metadata boosting) need user approval FIRST.

## What was built (hybrid retrieval)
Dense top-50 (pgvector HNSW, cosine) + Okapi BM25 top-50 in SQL (`content_tsv` generated column, k1=1.2, b=0.75, per-user stats at query time) -> RRF (k=60) in Python -> cross-encoder re-rank of top 30 (`Xenova/ms-marco-MiniLM-L-6-v2`, fastembed, batch 8) -> top 5. API hits gain `vector_rank`, `bm25_rank`, `rerank_score`. Migration `0003_bm25_columns.py`. Code: `backend/app/services/{hybrid_search,fusion,reranker}.py`, config in `core/config.py`.

## RAGAS-style evaluation (`backend/eval/`)
150 questions over 13 public-domain/fictional judgments (dev 50 / test 100 by hash). Variants v0..v5; v0 = old ts_rank_cd + vector (alpha 0.6). Test split, answerable (91):
V0 P 0.154 R 0.588 hit@5 0.670 MRR 0.474 -> V4 (full hybrid + re-rank) P 0.198 R 0.742 hit@5 0.791 MRR 0.610 (all paired-bootstrap CIs exclude 0). Latency p50 2 ms -> 667 ms. See docs/evaluation.md and docs/testing-and-ci.md section 11.
Eval DB: `case_compass_eval` (start Postgres with `service postgresql start`, password `postgres`). Run: see `backend/eval/README.md`.

## Open items
1. Tuning (Batch A6, branch `ticket/A6-eval-tuning`): done on the dev split only, 32 trials in `backend/eval/results/tuning_ledger.md`; no defensible gain, so the production defaults are unchanged and there is nothing to re-run on the test split for tuning. The single final test run (CC-115, `python -m eval.run --variant v4 --split test --final`, once per variant) is still to do after all code batches. Ideas needing owner approval, with their expected effect, are at the end of the ledger.
2. User must spot-check ~20% (about 30) of the 150 questions (`backend/eval/dataset/questions/*.jsonl`).
3. Merge `main-9v676o` -> `main`: awaiting approval.
4. Leftovers: Redis is now used (branch `ticket/B1-redis`: query cache, shared rate limits, optional and fail-open; no Redis sessions, CC-062 is Won't do); the stale root requirements.txt was deleted (dependencies live in backend/pyproject.toml); offered features: OCR for scanned PDFs, page numbers on chunks, Postgres job queue.
5. Pre-existing test non-idempotence: functional `test_register_login_me` fails with 409 if user `alice` is left in the DB.

## Environment notes
- Cloud containers are ephemeral: tools installed with uv/npx vanish with the container unless added to the environment setup script.
- Tests: smoke 4, unit 58, functional 5, frontend 5; unit coverage 78%.

## Cloud tooling
`scripts/cloud-setup.sh` installs graphify and pre-fetches the caveman CLI. It only runs automatically if it is saved as the environment's setup script (and `api.caveman.so` must be an allowed host for `cave login`). Without that, install by hand in each new session.
`.claude/skills/caveman-learn/SKILL.md` is the Caveman skill (installed with `cave tools skills install --no-pixel`). It is committed, so every cloud session that clones the repo gets it. Invoke as `/caveman-learn`. It needs the `caveman` binaries (`cave setup --install`) to produce reports.

## Agent roles (owner's standing instruction)
- Architect and tester agents run on the strongest available model at medium effort; raise the effort for security and penetration testing or hard design work.
- Developer agents run on the faster model.
- Each developer works in its own worktree and branch with its own test database. Worktrees branch from `main`, not from the working branch, so merge by cherry-pick and update `docs/REQUIREMENTS.md` ticket status in the working branch.
- The owner must not be asked to approve the same decision twice; decisions are recorded in `docs/REQUIREMENTS.md` (section "Owner answers and decisions").
- **Tester rule (owner):** besides code-driven smoke, functional and security tests, the tester must physically drive the running app in a real browser (Playwright with the pre-installed Chromium), click through every page and flow, and save screenshots as proof in `docs/test-evidence/<ticket-or-batch>/`. Any failure is raised as a defect ticket to the developer and architect, not just noted.
- **Autonomy limits:** agents may implement tickets and push to the working branch only. Merging to `main`, architecture proposals (query rewriting, parent-child or semantic chunking, GraphRAG, agentic RAG, LLM judge, re-ranker swap, metadata boosting) and spending decisions still need the owner's explicit approval.
- Gemini key: stored as an environment variable on the environment (applies from the next session start, not to a running session). If a live call returns 401/403, the fallback is a network secret for `generativelanguage.googleapis.com`.

## Branch workflow (owner approved)

- One branch per ticket, named `ticket/<batch>-<short-name>` (for example `ticket/A3-documents-api`), created from `main-9v676o`, built in its own git worktree by one developer agent. Pushing these branches is approved; pushing any other branch is not.
- CI runs on every branch push, so old regression tests are re-run by machine, not by agents.
- Tester step 1: check every acceptance criterion of the ticket against the code. If any is missing, return the ticket to the developer without further testing. Step 2 (only for complete tickets): test the ticket's changes and what CI cannot do (browser walkthrough with screenshots, pen tests, live model). Do not re-test old code.
- A passing ticket is merged into `main-9v676o`. Merging `main-9v676o` into `main` happens only through a pull request the owner approves.
