# Retest evidence: batch A3 (documents API hardening, defects T-A3-1 to T-A3-6)

Retest on 2026-12-20 of branch `ticket/A3-documents-api` (commit `29ad8bf`), on branch `retest/A3`.

| File | Shows |
|---|---|
| `01-limit-message-no-prefix.jpg` | T-A3-6. Documents page, 5,001 pasted characters with `MAX_RAW_TEXT_CHARS=5000`: `POST /api/documents` 422 and the page shows "Upload failed: raw_text is longer than 5000 characters". The text "Value error" is nowhere in the page (checked in the DOM, not only in the picture) |

Setup: Playwright 1.63 driving the system Google Chrome; API `uvicorn` (Python 3.13, one worker) on Postgres 16 + pgvector and a local RabbitMQ (private queue name); Vite dev server. Screenshot is a 1280 x 900 JPEG.

Measurements behind the verdicts (all against the running uvicorn unless noted; the hostile PDFs were built for this retest, not taken from the tests):

- 200 MB bomb (610,929 bytes, one page whose Flate content stream inflates to 209,715,198 bytes): default 30 s time box `201` after 9.05 s, `/health` median 3.3 ms, max 9.2 ms (idle max 4.4 ms). With `PDF_EXTRACT_TIMEOUT_SECONDS=3`: `422` after 3.04 s, `/health` max 18 ms, no child left.
- Memory bomb (1,517,149 bytes, one 1.5 GB string literal): `422` in 1.9 s; the child stops at 583 MB RSS under the 1024 MB `RLIMIT_AS`. With the cap off the same child reached 13.4 GB and was OOM-killed after 59 s.
- 10 bombs in parallel, 2 slots, 3 s box: queued, all `422` after 3.1 to 15.2 s, `/health` max 22 ms, no deadlock, no zombie.
- 200 uploads of a blank PDF (each fully parsed by a child, `422`): 291 ms each, API file descriptors 27 before and 27 after, no zombie.
- Open defects found: T-A3-7 (20 abandoned uploads delayed another user's normal upload to 30.1 s), T-A3-8 (child environment holds `DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `HF_TOKEN`), T-A3-9 (1.5 GB of child output raised the API's RSS to 3 GB), T-A3-10 (container with `--memory 2g`: 8 parallel memory bombs triggered the cgroup OOM killer). Details in `docs/REQUIREMENTS.md`; regression tests in `backend/tests/unit/test_a3_retest.py`.
