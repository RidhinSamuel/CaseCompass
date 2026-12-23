# D6 evidence: UI redesign in a real browser (Playwright, Chromium)

Ticket D6 (new look: sidebar layout, blue/lavender palette on white, dark theme, motion, responsive). Script: `playwright_run.js`
(`ingest_pending.py` runs the worker's function once for pending documents, `lease.pdf` is the uploaded PDF).

Stack: `npm run build` output served by nginx 1.24 using the repository's `frontend/nginx.conf` and
`frontend/security-headers.conf` (only the root path, the include path, the port 8186 and the upstream address `127.0.0.1:8106`
changed by `sed`), FastAPI (uvicorn) on a fresh Postgres 16 + pgvector database migrated to head, Redis, and `ci/fake_llm.py` as the LLM
(the answer text is a fixed sentence; retrieval, passages and tags are real). Chromium launched with `--no-sandbox`, trace off,
OS colour scheme set to dark (the app must still start white). Screenshots are JPEG, full page, at most 1280 px wide.
The browser could not fetch Google Fonts (the sandbox proxy blocks `fonts.googleapis.com`), so the screenshots use the system
fallback font, not Zalando Sans; the CSP lets the two font hosts through unchanged.

## What was clicked

1. Open `/login` with an OS dark preference and nothing saved: theme is white. Screenshot, then `/register`.
2. Register through the form; arrive on the Dashboard (empty).
3. Sidebar > Documents: Paste text, title, case ID `D6-DEMO`, tag `lease`, text; Queue Ingestion Job. Upload PDF with `lease.pdf`; Queue Ingestion Job.
4. Run the worker function once; reload; both documents show `ready`, source badges (PDF upload / Pasted text) shown.
5. Light tour through the sidebar: Dashboard (current page marked), Cases (the cases section; Cases marked current), open the case, Documents, Search (ask a question; answer and "Match n of N" passages), Settings, then an unknown URL (redirects to the Dashboard).
6. Click the sidebar theme button: dark; reload: still dark; `localStorage` holds it. Repeat the tour in dark. Log out: login page still dark. Log in again; Settings > Light radio switches back; log out.
7. New browser context at 375 x 812: login, register, log in; menu button visible and links hidden; open the menu from the keyboard (Enter), Escape closes it; the same tour through the menu; theme to dark and one more search.
8. New context with `prefers-reduced-motion: reduce`: computed `animation-name` of the cards and the two background glows is `none`.

## Result: 53 of 53 checks passed

- Zero `securitypolicyviolation` events and zero CSP errors in the console over the whole click-through; CSP header unchanged (style from `fonts.googleapis.com`, fonts from `fonts.gstatic.com`).
- `scrollWidth - innerWidth <= 0` on every screenshot, on all 26 screenshots (nine of them at 375 px).
- Default theme white on first visit despite an OS dark preference; dark persisted over reload and logout; `aria-current="page"` on exactly the current nav item (Dashboard, Cases).
- Search shows "Match n of N" and the passage text; reduced motion removes all animation.
- The Playwright e2e job script (`e2e/tests/journey.spec.ts`; its one selector change: the logout button is found by its name "Log out" instead of its title) also passed against the same stack with a real ingest worker (1 test passed, trace off): its selectors (labels, `Paste text`, `Queue Ingestion Job`, `.badge` `ready`, `Run Search`, `Log out` button, `Sign In`) match.
- Contrast is also checked from the CSS tokens in `frontend/tests/theme-contrast.test.ts`. The Docker image was not built (no Docker daemon); the CI `docker-images` and `e2e-browser` jobs do that.

## Follow-up after the independent tester (defects T-D6-1..10)

- `axe_longstrings_run.js` (run with `AXE=<axe-core 4.14 axe.min.js>`; the context uses `bypassCSP` only so axe can be injected, the CSP is asserted by `playwright_run.js`): a document with a 100-character case id and a 40-character unbroken tag is created through the API, the real ingest worker makes both documents ready, then login, register, dashboard, documents, case (long id), case (normal), search (long case selected, and with a result) and settings are opened at 320 px and 1360 px in light and dark. **78 of 78 checks passed**: zero horizontal overflow and axe-core (wcag2a, 2aa, 21a, 21aa, 22aa, best-practice) zero violations on every page, and at 320 px Escape returns focus to the Menu button and following a menu link focuses `<main>`.
- `backend_down_run.js` (the API process is stopped and restarted by the script's shell commands): 4 of 4 passed. Reload of a signed-in `/documents` with the API down shows "Cannot reach the server, try again." with Retry and stays on `/documents`; Retry works once the API is back; Login with the API down shows the same message; a wrong password with the API up shows the server's own message (`backend-down-reload.jpg`, `backend-down-login.jpg`).
- `playwright_run.js` re-run after the fixes: 53 of 53; all screenshots below were retaken.
- Not looked at in a browser: forced-colors mode and the print layout (the CSS rules exist and one test checks each; the tester's screenshots of the old behaviour are in `docs/test-evidence/D6-tester/`).

| File | What it shows |
|---|---|
| `dark-case-detail.jpg` | Case detail, dark |
| `dark-dashboard.jpg` | Dashboard, dark |
| `dark-documents.jpg` | Documents, dark |
| `dark-login.jpg` | Login in the dark theme (after logout; the choice persisted) |
| `dark-register.jpg` | Register, dark |
| `dark-search-result.jpg` | Search result, dark |
| `dark-settings.jpg` | Settings, dark |
| `light-case-detail.jpg` | Case detail (documents with source badges and tags, upload form, case search) |
| `light-dashboard-empty.jpg` | Dashboard right after registering (zero counts, no cases) |
| `light-dashboard.jpg` | Dashboard with data (highlighted stat card, case card, recent documents) |
| `light-documents-paste-queued.jpg` | Documents: pasted text with a tag queued (success message) |
| `light-documents-pdf-queued.jpg` | Documents: PDF queued |
| `light-documents.jpg` | Documents list: ready badges, PDF upload / Pasted text badges, tag chips |
| `light-login.jpg` | Login, white theme (first visit, OS preference dark, nothing saved) |
| `light-register.jpg` | Register |
| `light-search-result.jpg` | Search: answer card and passage cards with "Match n of N" |
| `light-settings.jpg` | Settings: theme radios, profile, models, data isolation |
| `mobile-case-detail.jpg` | Case detail at 375 px |
| `mobile-dark-search-result.jpg` | Search result at 375 px in the dark theme |
| `mobile-dashboard.jpg` | Dashboard at 375 px |
| `mobile-documents.jpg` | Documents at 375 px |
| `mobile-login.jpg` | Login at 375 px |
| `mobile-menu-open.jpg` | Dashboard at 375 px with the menu open (opened from the keyboard) |
| `mobile-register.jpg` | Register at 375 px |
| `mobile-search-result.jpg` | Search result at 375 px |
| `mobile-settings.jpg` | Settings at 375 px |
| `backend-down-reload.jpg` | Reload of Documents with the API stopped: "Cannot reach the server" and Retry |
| `backend-down-login.jpg` | Login with the API stopped |
