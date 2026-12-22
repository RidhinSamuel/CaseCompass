# U1 tester evidence (CC-091, CC-104, CC-110, CC-111, CC-113, CC-114)

Independent tester, branch `test/U1` (from `main-9v676o`, no application code changed). None of these tickets
changes the UI, so there are no screenshots; the evidence is scripts and recorded output against real services:
Postgres 16 + pgvector (fresh databases), Redis, RabbitMQ, uvicorn, the ingest worker, a real nginx with the
shipped `frontend/nginx.conf`, and the real embedding and re-rank models. The test split was **not** run or
scored (the `--final` lock is reserved for CC-115). Docker was not available, so `docker compose up` and
`ci/nginx_test.sh` (container based) were not run; nginx was run directly instead.

Baseline suites on the branch tip: ruff clean (`app tests eval alembic ../ci`); smoke 9 passed; unit 1015 passed,
1 skipped, 10 xfailed (the new strict ones), coverage 91.96% (gate 89%); security 80 passed, 191 skipped;
eval tests (unit + smoke + DB smoke with `RUN_FUNCTIONAL_TESTS=1`) 64 passed.

| File | What it shows |
|---|---|
| 01_guard_cli_attempts.txt | `eval.run` with `--split test/all` without `--final`, odd spellings, `--split dev --final`: all refused before any test question is read |
| 02_guard_lock_attacks.txt | 15 attacks on the lock (temp lock path): second run, delete lock / `.head`, empty, `{}`, `[]`, bad UTF-8, edited entry, aliases `V4`, `v4 `, 4 concurrent writers. Only deleting all three guard files resets it (documented) |
| 03_out_overwrites_final_results.txt | T-U1-3: a dev run with `--out v4.json` replaced the committed final-run file (restored with `git checkout`) |
| 04_dev_rerun_vs_committed.txt, 05_dev_rerun_variants.txt | clean eval DB (376 chunks): V0 to V5 and the V4 baseline on dev equal the committed dev results (0 metric differences; only chunk ids differ because ids are random per database) |
| 06_ragas_parity.txt | independent RAGAS comparison, dev, k = 3, 5, 8: 276 of 276 values equal |
| 07_summary_test_regenerated.md | `eval.report` on the committed per-question files reproduces `summary_test.md` (only a trailing blank line differs) and the README table |
| 08_ledger_integrity.txt, 09_tune_repro_and_file_opens.txt | 32 trials, ids 1..32, all dev, means recomputed; two trials re-run (recall 0.8043 and 0.8152 as in the ledger; the 2 extra ledger rows were discarded with `git checkout`); `strace` of the tuner: no `results/*test*` file opened |
| 10_mutation_tests.txt | 18 mutants of the metric, split and guard code against the eval tests: 14 killed, 2 real gaps (T-U1-5), 2 equivalent |
| 11_log_redaction_leaks.txt | T-U1-4: 17 of 34 probe strings left the secret in the clear |
| 12 to 18 `_live_*.txt` | real uvicorn + worker: request id handling (valid, 64/65 chars, unicode, duplicate header, 404/405/422/401, CORS), `/metrics` families and cardinality (600 random paths gave one `unmatched` series), worker metrics on its own port, sweeper counts, `/ready` through a cut broker connection (`rabbitmq: down` within 1 s, 200 kept), JSON log format and forged paths, nginx `/metrics` 404, exact counters under 2000 requests at 50 threads |
| scripts/ | the probes (hygiene scan, lock attacks, mutation runner, redaction, RAGAS parity) |

Defects: T-U1-1 to T-U1-7 in `docs/REQUIREMENTS.md`. Strict xfail tests: `backend/tests/unit/test_u1_tester.py`
(10 xfail + 2 regression tests that pass) and `backend/tests/functional/test_u1_tester_db.py` (1 xfail).
The test databases and the temporary role used were local and are not part of the repo.
