# D13 evidence: T-R3-4 (case filter labels)

Setup: `npx vite --port 5198` in `frontend/`, Chromium (Playwright) at 320 x 700; `/api/` requests answered by route stubs (`GET /api/auth/me`, `GET /api/documents` with two documents whose case ids are `Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Order-1-Bench-Final-Hearing-Notes` and the same with `Order-2`). No backend was running, so this shows the rendering only.

Steps: open `/search`, read the options of the case filter, check horizontal overflow.

Result: the labels are `Writ-Petition-Civil-…nal-Hearing-Notes #5b81` and `... #dbc1` (different), `value` and `title` hold the full id, and `scrollWidth > innerWidth` is false.

Screenshot: `T-R3-4-search-320-middle-differs.jpg` (dropdown closed; labels read from the DOM).
