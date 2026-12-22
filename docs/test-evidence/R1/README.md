# R1 retest: browser run

Independent retester, 2026-12-22. Real Chromium (Google Chrome for Testing 158 through Playwright) against a local stack: API (`uvicorn`, Postgres with pgvector, Redis, RabbitMQ), the real ingest worker with the local embedding model, the Vite dev server of the current tip, and the stub LLM `ci/fake_llm.py` (answers `FAKE-LLM-ANSWER [1]`; no provider call, dummy key). Script: [`playwright_run.js`](playwright_run.js). Result: 10 of 10 checks passed.

What was clicked, in order:

| Step | Result | Screenshot |
|---|---|---|
| Register user A | lands on the dashboard | `01-registered-dashboard.jpg` |
| Log out, log in again | login form, then dashboard | `02-login-form.jpg` |
| Paste text (interest note, case `R1-DEMO`) and upload the sample PDF | both reach `ready` | `03-pdf-form.jpg`, `04-documents-ready.jpg` |
| Search "Did the COVID-19 pandemic excuse the whole delay ...?" | stub answer shown (kept by `rag.check_answer`, it has `[1]`); five passages labelled "MATCH 1 OF 5" to "MATCH 5 OF 5" (the label is `Match n of N`, upper-cased by CSS); no "Relevance" percentage anywhere | `05-search-match-n-of-N.jpg`, `05b-search-full.jpg` |
| Register user B, same search | "I could not find that in your documents." (isolation) | `06-second-user-not-found.jpg` |
| Log out, open `/search` | redirected to the login page | `07-logged-out.jpg` |

Not shown: a real model answer (the stub is used on purpose; live model checks are in the R1 section of `docs/REQUIREMENTS.md`, T-D1-4 and T-R1-1).
