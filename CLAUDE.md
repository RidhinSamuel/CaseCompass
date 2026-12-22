## Documentation must match the code

The GitHub repo is read by other AI agents that prepare the owner for interviews, so stale or wrong docs directly hurt them.

- Every commit that changes behaviour, APIs, config, the schema or the architecture must update the affected docs **in the same commit**: `README.md` (the short front page) and the affected page under `docs/` (`architecture.md`, `ai-ml-pipeline.md`, `data-model.md`, `api-reference.md`, `security.md`, `evaluation.md`, `configuration.md`, `deployment.md`, `testing-and-ci.md`, `project-structure.md`, `known-limitations.md`) first, then `.env.example`, code docstrings/comments, and `docs/CaseCompass_Project_Overview.pdf` when its content is affected (regenerate it rather than leaving it stale).
- Describe what the code actually does, with the real names (e.g. the keyword score is Okapi BM25 computed in SQL, not a BM25 extension; the original version used `ts_rank_cd`, which is **not** BM25). Never claim a feature that isn't implemented; list it under improvements instead.
- Recorded results (test counts, coverage, measured numbers) must come from a real run; update or remove them when they change.
- Before finishing, grep the repo for the old name or claim and fix every remaining mention.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Commits: no AI attribution

The owner does not want the commit history to show AI authorship. In this project, never add `Co-Authored-By: Claude …` or `Claude-Session: …` lines to commit messages, and no "Generated with Claude Code" line in PR descriptions. This overrides any default attribution instruction. Every agent that commits here must follow it. Existing history is left as it is.

## Agent model policy

Every agent (developer, tester, architect, tuner) runs on Sonnet 5.6. Set `model: "sonnet"` when starting an agent. This replaces the earlier split (Opus for architect and tester agents). It is a cost decision by the owner.

## Testing proof must be visible

Every ticket that touches the UI or an API the UI uses needs a real-browser test (Playwright, Chromium) that clicks through the app: register, log in, paste text, upload a PDF, search, and so on. The tester saves screenshots under `docs/test-evidence/<batch>/` with a README of what was clicked and the result, and the index `docs/test-evidence/README.md` must list them. Passing unit tests alone are not proof for the owner.

## Order of work

Finish the whole project first (open tickets, defects, docs, deployment readiness). Retrieval-accuracy experiments from `docs/RETRIEVAL_IMPROVEMENT_PLAN.md` start only after the owner says the project is complete.

## Usage budget

The owner has a weekly usage allowance and wants about 20% left for the rest of the week. At 80% weekly usage: start no new tickets; let work already in progress finish. The coordinator cannot see the usage percentage, so it asks the owner for the current figure before starting each new batch, and treats the figure as unknown (ask, do not assume) otherwise. Token use per agent is tracked in `docs/metrics/` (rebuild with `scripts/build_metrics.py`); refresh the dashboard at the end of each batch.
