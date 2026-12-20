# Tester evidence: batch A3 (documents API hardening)

Playwright (pre-installed Chromium, no trace) on 2026-12-20 against a local stack: API (`uvicorn`, Python 3.13) on Postgres 16 + pgvector, Vite dev server, no broker (publish fails and is logged; documents stay `pending`). The API was started with `MAX_RAW_TEXT_CHARS=5000` and `MAX_PDF_PAGES=50` so the limits are reachable from the form. The user registered as `a3ui...@Example.com` and logged in with the address in capitals (email case folding, CC-054).

| File | Shows |
|---|---|
| `01-pdf-upload-ok.jpg` | One-page PDF with case id `CASE-A3`: `POST /api/documents/upload` 201, listed as `pending`, "Pages read: 1 / 1" |
| `02-paste-text-ok.jpg` | Pasted text: `POST /api/documents` 201, listed |
| `03-raw-text-422.jpg` | 5,001 pasted characters: `422`, the page shows "Upload failed: Value error, raw_text is longer than 5000 characters" (the "Value error," prefix is T-A3-6); nothing stored |
| `04-pdf-pages-422.jpg` | A 51-page PDF: `422`, "Upload failed: PDF has 51 pages; the limit is 50 pages"; nothing stored |

Screenshots are downscaled JPEGs (1280 px wide). API-level adversarial results and defects T-A3-1 to T-A3-6 are in `docs/REQUIREMENTS.md` (defect table); regression tests in `backend/tests/unit/test_a3_tester.py` and `backend/tests/functional/test_a3_tester_db.py`.
