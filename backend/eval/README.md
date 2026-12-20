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

- **Split:** a hash of the question id puts 50 questions in `dev` and 100 in
  `test`. Tuning may look only at `dev`. Headline numbers are on `test`.
- **Caveat:** the questions were machine-written and only partly checked by a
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
| `context_precision` | RAGAS `IDBasedContextPrecision` | share of the 5 retrieved chunks that are relevant |
| `context_recall` | RAGAS `IDBasedContextRecall` | share of the question's evidence quotes covered by a retrieved chunk |
| `hit@5` | harness | 1 if any relevant chunk is in the top 5 |
| `mrr@10` | harness | 1 / rank of the first relevant chunk (0 if not in the top 10) |
| `ndcg@10` | harness | rank-discounted gain, binary relevance |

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
for v in v0 v1 v2 v3 v4 v5; do uv run python -m eval.run --variant $v; done
uv run python -m eval.report v0 v1 v2 v3 v4 v5 --split test --out summary_test.md
```

Pipeline settings come from the usual environment variables. For example,
`RRF_K=30 RERANK_CANDIDATES=40 python -m eval.run --variant v4 --split dev --out tune_x.json`
tries different settings.
