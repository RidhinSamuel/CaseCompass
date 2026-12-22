# Retrieval evaluation (RAGAS)

Measures how well retrieval finds the passages that answer a question. It
compares the original search (V0) with each stage of the current pipeline.
Results are in [`results/`](results/).

## Dataset (`dataset/`)

- **Corpus:** 13 judgments, 376 chunks at the app's 800/120 chunking.
  - 12 Georgia Court of Appeals opinions from the
    [Caselaw Access Project](https://case.law/), via the
    `common-pile/caselaw_access_project_filtered` dataset on Hugging Face (public
    domain). Most are construction and lease disputes, chosen so that documents
    look alike and a weak retriever gets confused.
  - The fictional sample *Meera Raghavan v. Coastline Builders*.

  `corpus.json` lists each file's source.
- **Questions:** 150 in `questions/<doc_id>.jsonl`, written by Claude subagents
  from the full text of each document. Each has a reference answer and one or
  more evidence quotes copied verbatim from the document. `check_questions.py`
  checks that every quote is verbatim.

  | Type | Count | Meaning |
  |---|---|---|
  | exact | 50 | reuses distinctive terms (names, sections, amounts) |
  | paraphrase | 50 | same fact in everyday words, avoiding the document's wording |
  | multi_chunk | 37 | needs two passages more than ~1,500 characters apart |
  | unanswerable | 13 | on-topic, but no document answers it (excluded from retrieval scores) |

- **Split:** a hash of the question id puts 50 questions in `dev` (46 answerable)
  and 100 in `test`. The split is frozen in `dataset/split_manifest.json` and a
  unit test checks it. Tuning may look only at `dev`. Headline numbers are on
  `test`. `eval.run` defaults to `--split dev`; `--split test` or `all` needs
  `--final` and each variant can be run that way once (`results/final_run.lock.json` plus its `.head` and `.flock` files: a hash chain, an exclusive file lock and atomic writes; so a deleted,
  edited or corrupt lock stops the run instead of letting a second final run through;
  tamper-evident, not tamper-proof). `load_questions("dev")` skips test-split
  lines before parsing them.
  One dev question (cap_08-q10) cites the same evidence passage as a test question.
- **Caveat:** the questions were machine-written. An agent audit of all 150 is in `docs/eval_question_review.md` (owner confirmation of its 30-item list is still pending), and they were only partly checked by a
  person. Treat small differences with care.

## How relevance is defined

Evidence quotes are mapped to chunks when the evaluation runs, so changing the
chunking does not invalidate the dataset. A chunk is **relevant** if it
contains at least 50% of some evidence quote. If a quote straddles two chunks
and neither holds half of it, the chunk with the larger share counts.

## Metrics (no LLM needed, so every run is repeatable)

All are computed on the top `k = 5` chunks, which is what the LLM receives,
except the `@10` metrics.

| Metric | Source | Definition |
|---|---|---|
| `context_precision` | same formula as RAGAS `IDBasedContextPrecision` | share of the 5 retrieved chunks that are relevant |
| `context_recall` | same formula as RAGAS `IDBasedContextRecall` | share of the question's evidence quotes covered by a retrieved chunk |
| `hit@5` | harness | 1 if any relevant chunk is in the top 5 |
| `mrr@10` | harness | 1 / rank of the first relevant chunk (0 if not in the top 10) |
| `ndcg@10` | harness | rank-discounted gain, binary relevance |

Precision and recall are written out in `metrics.py` (plain arithmetic, so the unit
tests run without the `eval` extra). They agreed with RAGAS itself in all 138 question-k pairs
(46 dev questions x k = 3, 5, 8; each pair compares precision and recall, so 276 values, all equal in
the independent tester's re-run), and a unit test repeats the check when RAGAS is
installed.

**Precision ceiling:** most questions have only 1–2 relevant chunks (1.33 on
average), so the best possible precision@5 is about **0.27**, not 1.0.

Answer-level RAGAS metrics (faithfulness, answer relevancy) need an LLM judge.
They are **not** run here, because no hosted LLM is available in the evaluation
environment.

## Variants

| Id | Pipeline |
|---|---|
| `v0` | Original search, frozen in `legacy.py`: vector top-10 + `ts_rank_cd` top-10 (all query terms ANDed), `0.6·cosine + 0.4·ts_rank_cd`, keyword-only hits dropped |
| `v1` | Dense only (pgvector cosine) |
| `v2` | BM25 only (computed in SQL) |
| `v3` | RRF(dense, BM25) |
| `v4` | RRF(dense, BM25) + cross-encoder re-rank. **This is what the app runs.** |
| `v5` | Dense + cross-encoder re-rank (separates the re-ranker's gain from BM25's) |

## Running it

```bash
cd backend
uv sync --extra dev --extra eval
createdb case_compass_eval && psql -d case_compass_eval -c 'CREATE EXTENSION vector'
export EVAL_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/case_compass_eval
DATABASE_URL=$EVAL_DATABASE_URL uv run alembic upgrade head
uv run python -m eval.ingest                       # chunk + embed the corpus (~15 s)
uv run python -m eval.ingest --docs cap_03,cap_04  # or only some documents
for v in v0 v1 v2 v3 v4 v5; do uv run python -m eval.run --variant $v; done   # dev split -> results/<v>_dev.json
uv run python -m eval.run --variant v4 --out dev_baseline.json            # the committed V4 dev baseline (with intervals)
uv run python -m eval.report v0_dev v1_dev v2_dev v3_dev dev_baseline v5_dev --split dev --baseline v0_dev
```

`--out` takes a plain file name in `results/` and refuses to replace an existing result whose `split` or `variant` differs from the run's (a dev run named `v4.json` would otherwise overwrite the committed final run; T-U1-3). `eval.report` has no split guard: it prints whatever the named result files hold, by design for the committed final run (the split filter only selects rows).

The committed `results/v0..v5.json` and `summary_test.md` are the earlier test-split
run. A new test-split run is the single final measurement (CC-115):
`python -m eval.run --variant v4 --split test --final`.

Pipeline settings come from the usual environment variables. For example,
`RRF_K=30 RERANK_CANDIDATES=40 python -m eval.run --variant v4 --split dev --out tune_x.json`
tries different settings.

## Tuning on dev (`tune.py`)

`python -m eval.tune run NAME key=value ...` (or `batch FILE`) scores one setting set on
the dev questions and appends it to `results/tuning_ledger.json`; `render` rebuilds
`results/tuning_ledger.md`. Settings: `candidates`, `rrf_k`, `rerank_n`, `k1`, `b`,
`top_k`, `per_doc_cap`, `min_score`. It calls the app's own `retrieve_candidates`, `fuse`
and `apply_rerank`, and caches the cross-encoder's outputs, so a trial takes seconds. The
ledger lists every trial with its dev metrics, paired 95% bootstrap intervals against the
baseline, the date, the seed and the decision. Result of the first tuning round: no defensible gain
over the production defaults (see the summary at the end of the ledger).

## Tests

`tests/unit/test_eval_*.py` (metric arithmetic, the 50% rule, the split guard, frozen
split, schema, no question text in the corpus, ledger is dev-only), `tests/smoke/test_eval_smoke.py`
(harness on a 3-document subset with no database or models) and
`tests/functional/test_eval_smoke_db.py` (ingest and run V1 to V3 on Postgres with a hashing
embedder). They run in CI. The `eval-smoke` CI job also runs the real CLI (`eval.ingest`, then `eval.run` for v0 and v3, dev split, 3 documents, real cached embedding model) and `ci/eval_smoke_check.py` on the result files.
