# CC-034 (ticket C1) independent tester evidence

Branch tested: `ticket/C1-chunk-metadata` at `01b1db8`. Run on 2026-12-22 against a real
Postgres 16 + pgvector, real Redis, the local fastembed embedder, the fake LLM `ci/fake_llm.py`
and the Vite dev server. No RabbitMQ in this sandbox, so the ingest worker function
(`ingest_worker.process_document`) was called directly by `ingest_pending.py` between the upload
and the search steps. Browser: Google Chrome via Playwright, viewport 1280 (390 for mobile),
`deviceScaleFactor` 1, JPEG quality 70.

Run script: `playwright_run.js` (27 checks, all pass, results in `results.json`); `paste_probe.js`
(defect T-C1-1). Sample PDF: `appeal.pdf` (one page, two sentences).

| Screenshot | What was done | Expected | Actual |
|---|---|---|---|
| `01-tag-input-keyboard-limit-10.jpg` | Registered user A, opened Documents, focused the tag field by keyboard, typed `Lease` Enter, `LEASE` Enter, `  lease  ` Enter, then 9 more tags and an 11th | One chip `lease` (duplicates collapse), Enter does not submit the form, 10 chips max, 11th gives an alert | As expected |
| `02-documents-badges-tags.jpg` | A pasted a tagged note, uploaded `appeal.pdf` with tags (one left unfinished, added on blur), pasted an untagged memo; ran the worker; reloaded Documents | "Pasted text" x2, "PDF upload" x1; chips `lease`, `roof repair`, `appeal`, `court`; none for the untagged memo; no document of user B | As expected |
| `03-case-detail-badges-tags.jpg` | Opened `/cases/C1T-CASE` | 3 badges, tag chips, tag input in the case upload form | As expected |
| `04-case-search-hits.jpg` | Asked "Who must repair the roof?" in Case detail | Hits with source badge and tags; fake LLM answer; no text of B | As expected |
| `05-search-page-hits.jpg` | AI Search page, "repair the roof" | Hits with badges | As expected (the page has no tag or source control: documented limit) |
| `06-user-b-documents.jpg` | Second browser context, user B | Only B's own document | As expected |
| `07-mobile-documents.jpg`, `08-mobile-case-detail.jpg` | 390 px wide, Documents and Case detail | No horizontal scroll, chips wrap | As expected |
| `09-mobile-tag-error.jpg` | 390 px, typed 50 characters, Enter | Error "A tag can have at most 40 characters." and no horizontal scroll | As expected |
| `10-paste-comma-list-one-tag.jpg` | Typed/pasted `lease, appeal, roof` then Enter | (Expected by a user: 3 tags) | One chip `lease, appeal, roof` - defect T-C1-1 (Low) |

API checks made in the logged-in browser session (same run, in `results.json`): no filter returns
A's 3 documents only; `tags: ["LEASE"]` returns only A's lease note although B has the same tag and
a stronger match; any-of, unknown tag (0 hits), `source=upload`, `source=paste` + tag, SQL-looking
tag (200, 0 hits); 41-character tag, 11 tags, NUL, and an RTL-override character are all `422`.
