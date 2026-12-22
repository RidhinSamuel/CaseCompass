# D11 evidence: T-R2-5 (case filter labels)

Setup: `npx vite --port 5199` in `frontend/`, Chromium (Playwright, `--trace` off) at 320 x 700. The `/api/` requests were answered by Playwright route stubs: `GET /api/auth/me` (a user) and `GET /api/documents` (two documents whose case ids are `Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Bench-A` and `...-B`, 61 characters, same first 40). No backend was running, so this checks the rendering only.

Steps: open `/search`, read the options of the case filter, check horizontal overflow.

Result:
- option labels `Writ-Petition-Civil-…igh-Court-Bench-A` and `Writ-Petition-Civil-…igh-Court-Bench-B` (different), `value` and `title` hold the full 61-character id;
- `document.documentElement.scrollWidth > innerWidth` is false (no horizontal overflow).

Screenshot: `T-R2-5-search-320-two-long-case-ids.jpg` (the dropdown is closed in the picture; the labels above were read from the DOM).
