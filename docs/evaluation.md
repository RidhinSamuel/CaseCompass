# Evaluation: does retrieval work?

The retrieval half of section 11 of the former single-file README. Tests and CI are in [testing and CI](testing-and-ci.md).


## Benchmark versions (V0 to V5)

Defined in [`backend/eval/README.md`](../backend/eval/README.md); the harness, dataset (150 questions, 13 judgments, dev 50 / test 100) and every result file are in [`backend/eval/`](../backend/eval/).

| Version | Pipeline |
|---|---|
| V0 | Original search, frozen in `legacy.py`: vector top-10 + `ts_rank_cd` top-10 (all query terms ANDed), `0.6 x cosine + 0.4 x ts_rank_cd`, keyword-only hits dropped |
| V1 | Dense only (pgvector cosine) |
| V2 | BM25 only (computed in SQL) |
| V3 | RRF(dense, BM25) |
| V4 | RRF(dense, BM25) + cross-encoder re-rank. **This is what the app runs** |
| V5 | Dense + cross-encoder re-rank (separates the re-ranker's gain from BM25's) |

Test split (91 answerable questions, recorded 2026-12-12, `backend/eval/results/summary_test.md`), the numbers asked for most often:

| Version | Recall | Hit@5 | Precision | MRR@10 |
|---|---|---|---|---|
| V0 | 0.588 | 0.670 | 0.154 | 0.474 |
| V1 | 0.582 | 0.659 | 0.152 | 0.473 |
| V2 | 0.709 | 0.758 | 0.180 | 0.550 |
| V3 | 0.692 | 0.758 | 0.180 | 0.519 |
| V4 | 0.742 | 0.791 | 0.198 | 0.610 |
| V5 | 0.725 | 0.780 | 0.193 | 0.598 |

(Recall is context recall, precision is context precision, both on the top 5 chunks. The full table with nDCG, intervals and latency follows below.)

## 11. Retrieval quality: RAGAS evaluation, before vs after

Harness and dataset: [`backend/eval/`](../backend/eval/README.md).

- **Corpus:** 13 judgments, 376 chunks. 12 are public-domain Georgia Court of Appeals opinions from the Caselaw Access Project, mostly construction and lease disputes chosen to look alike. The 13th is the fictional sample.
- **Questions:** 150, each with a reference answer and evidence quotes copied verbatim from the judgment. 50 exact-term, 50 paraphrased, 37 needing two distant passages, 13 unanswerable.
- **Split:** 50 for tuning (`dev`, 46 answerable), **100 held out** (`test`) for the numbers in the table below. The 91 answerable test questions are scored. The split is a hash of the question id, frozen in `backend/eval/dataset/split_manifest.json` and checked by a unit test. `eval.run` defaults to `dev` and refuses `--split test` or `all` without `--final`; each variant can be run with `--final` only once (a lock file records it).
- **Metrics:** context precision and recall on the top 5 chunks (the same formulas as RAGAS `IDBasedContextPrecision` / `IDBasedContextRecall`, written out in `eval/metrics.py`; on the 46 dev questions at k = 3, 5 and 8 they gave identical values to RAGAS in all 138 question-k pairs (46 questions x 3 values of k; each pair compares both precision and recall, so 276 values; the 276 of 276 figure is the independent tester's re-run, not a run of this batch), and a unit test repeats that check whenever RAGAS is installed), plus hit@5, MRR@10 and nDCG@10. None of them uses an LLM, so the numbers are repeatable.

Recorded run, December 2026. Δ is against V0, with a 95% paired-bootstrap interval:

| Variant | Context precision | Context recall | Hit@5 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|
| **V0** original (cosine + `ts_rank_cd`) | 0.154 | 0.588 | 0.670 | 0.474 | 0.507 |
| V1 dense only | 0.152 | 0.582 | 0.659 | 0.473 | 0.507 |
| V2 BM25 only | 0.180 | 0.709 | 0.758 | 0.550 | 0.588 |
| V3 RRF(dense, BM25) | 0.180 | 0.692 | 0.758 | 0.519 | 0.567 |
| **V4 RRF + re-rank (shipped)** | **0.198** (+0.044 [+0.024, +0.066]) | **0.742** (+0.154 [+0.077, +0.236]) | **0.791** (+0.121 [+0.044, +0.198]) | **0.610** (+0.136 [+0.065, +0.207]) | **0.635** (+0.128 [+0.066, +0.193]) |
| V5 dense + re-rank | 0.193 | 0.725 | 0.780 | 0.598 | 0.619 |

**What it shows**
- **Every metric improved, and the intervals exclude zero.** Precision rose 29% and recall 26%.
- **Precision has a ceiling:** most questions have only 1–2 relevant chunks, so the best possible precision@5 is about **0.27**. V4 reaches 75% of that ceiling; V0 reached 58%.
- **The old keyword part added almost nothing.** V0 ≈ V1 (dense only), because ANDing every query term made `ts_rank_cd` match long questions rarely.
- **BM25 alone beats dense alone on this corpus,** since legal questions name parties, statutes and amounts.
- **The re-ranker gives the biggest single gain.**

**Caveats**
- The questions were written by Claude subagents. An agent audit of all 150 (gold quotes, labels, duplicates, dev/test overlap, unanswerable checks) is in `docs/eval_question_review.md`: one reference-answer error was fixed and 12 items are marked doubtful. It lists 30 items for the owner to confirm; that human confirmation (CC-112) is still pending, so the caveat stays.
- The corpus is small, 376 chunks.
- Answer-level metrics (faithfulness, answer relevancy) need an LLM judge and were **not** run.

### Dev split: baseline and parameter tuning (CC-113, CC-114)

The test-split table above is the only held-out result. Tuning looked at the 50 dev questions only (46 answerable, so one question moves hit@5 by 0.022). Same pipelines on **dev** (run 2026-12-22; the Δ-against-V0 paired-bootstrap intervals are in `backend/eval/results/summary_dev.md`):

| Variant | Context precision | Context recall | Hit@5 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|
| V0 original (V1 gives the same values on dev) | 0.165 | 0.630 | 0.717 | 0.486 | 0.514 |
| V2 BM25 only | 0.196 | 0.772 | 0.826 | 0.638 | 0.672 |
| V3 RRF(dense, BM25) | 0.196 | 0.750 | 0.826 | 0.577 | 0.621 |
| **V4 RRF + re-rank (shipped; the dev baseline)** | **0.200** [0.165, 0.235] | **0.761** [0.641, 0.870] | **0.826** [0.717, 0.935] | **0.611** [0.502, 0.719] | **0.653** [0.567, 0.739] |
| V5 dense + re-rank | 0.200 | 0.761 | 0.826 | 0.586 | 0.615 |

(The brackets on V4 are its own 95% bootstrap interval, `results/dev_baseline.json`. Latency p50 on this machine: V4 about 820 ms, dominated by the re-ranker.)

**Tuning result: no change.** 32 trials, all in the ledger [`backend/eval/results/tuning_ledger.md`](../backend/eval/results/tuning_ledger.md) (full records in `tuning_ledger.json`): `RETRIEVAL_CANDIDATES`, `RRF_K`, `RERANK_CANDIDATES`, `BM25_K1`, `BM25_B`, then combinations, plus a higher final `top_k`, a per-document cap and a minimum re-rank score for the known defect L4. The best trials were `RERANK_CANDIDATES=20` (recall +0.054 [-0.011, +0.130], hit@5 +0.065 [0.000, +0.152], 3 questions better, 1 worse) and `RETRIEVAL_CANDIDATES=100` (recall and hit@5 +0.043 [0.000, +0.109], 2 better, 0 worse). Neither is adopted: the baseline's own interval is about ±0.11, the effect is not monotonic in the setting (`RERANK_CANDIDATES` 15, 20, 30, 50 give +0.011, +0.054, 0, 0), and 100 candidates per branch is a third of this 376-chunk corpus. `RRF_K`, `BM25_K1`, `BM25_B` and candidates of 20 or 30 change nothing at k = 5, because the cross-encoder re-sorts the fused top 30. A per-document cap (recall -0.24 for cap 2) and a minimum re-rank score (-0.12 at 0.05) make results worse. A higher final top_k raises dev recall and hit (top 8: 0.870 and 0.913; top 10: 0.902 and 0.935) but lowers precision (0.141 and 0.117) and sends more text to the LLM; it needs the owner's decision, as do the other ideas listed with their expected effect at the end of the ledger. The defaults in `config.py` are unchanged. The owner's target for the later single test run is recall ≥ 0.85 and hit@5 ≥ 0.90; the dev baseline is 0.761 and 0.826, so parameter tuning alone is not expected to reach it.

### Parity of the ONNX models after removing fastembed (D15)

The embedder and cross-encoder moved from the `fastembed` package to direct ONNX Runtime + `tokenizers` use. Held to the old behaviour: `backend/tests/fixtures/onnx_parity/baseline.npz` stores what fastembed produced for the 376 chunks of the eval corpus, the 50 dev questions and 50 query/passage re-rank pairs; `tests/functional/test_d15_onnx_parity.py` recomputes them. Measured 2026-12-23: the maximum absolute difference is 0.0 for chunk vectors, query vectors and cross-encoder scores (the arrays are identical), and `python -m eval.run --variant v4 --split dev` gives precision 0.200, recall 0.761, hit@5 0.826, MRR@10 0.611, nDCG@10 0.653 on 46 questions, equal to the committed dev baseline.

