# A6 tester evidence (CC-110, CC-111, CC-113, CC-114)

No UI in this ticket, so a browser test does not apply. Instead the eval README commands were run end to end
on a fresh Postgres database (migrations, ingest of 376 chunks, V0 to V5 on the dev split only, report).
The test split was not run or read for scoring; the committed test-split results were not touched.

| File | What it shows |
|---|---|
| 00_guard_attacks.txt | attempts to run test/all without `--final`, and to bypass or tamper with the lock |
| 01_setup_ingest.txt | alembic upgrade and `eval.ingest` on a fresh DB: 376 chunks |
| 02_run_variants.txt | `eval.run` for v0..v5 and V4 as the baseline (dev, 46 answerable) |
| 03_report_summary.md | `eval.report` summary generated from those runs |
| 04_hand_metrics.txt | independent recomputation (own code) of precision, recall, hit, MRR, nDCG for 3 dev questions: all equal to `metrics.py` |
| 05_tune_name_reuse.txt | `eval.tune run baseline` refused: names cannot be reused |
| 06_lint_smoke_unit.txt | ruff clean; smoke 9 passed; unit 724 passed, 17 xfailed, coverage 92.94% (gate 89%) |
| 07_functional_eval_tests.txt | functional with RUN_FUNCTIONAL_TESTS=1: 90 passed, 50 skipped (Redis not set), 4 xfailed |
| 08_eval_tests_verbose.txt | the 55 eval tests (metrics, guard, dataset, smoke, DB smoke): 55 passed |

Result: V4 on a fresh DB gives precision 0.2000, recall 0.7609, hit@5 0.8261, MRR 0.6106, nDCG 0.6533, and every
per-question metric equals `results/dev_baseline.json`. Latency differs by machine load (p50 1813 ms vs 824 ms committed).
