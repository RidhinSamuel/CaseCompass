# D6 tester evidence: UI redesign, independent run (Playwright, Chromium 1243)

Tester run, 2026-12-22, branch `test/D6` (ticket branch merged with the current base). Built app (`npm run build`) served by nginx 1.24 with the
repository's real `frontend/nginx.conf` and `security-headers.conf` (only root, include path, port 8293 and upstream 127.0.0.1:8292 changed with
`sed`), FastAPI (uvicorn) on a fresh Postgres 16 + pgvector database at head, Redis, `ci/fake_llm.py` as the LLM, the worker function run once
for pending documents. Chromium `--no-sandbox`, trace off. The sandbox cannot reach Google Fonts, so the fallback font was used (Zalando Sans
itself was not tested). Seed data: a user with a 100-character name and a 160-character email, 53 documents in 52 cases (a 100-character case id, an
HTML-looking case id), a 300-character title, 40-character tags, ten tags on one document, and `<img onerror>` / `<script>` / `<b>` payloads in title, tag, case id and (via a route
stub) the answer and passage text; an empty user.

## What was clicked

1. Matrix: login, register, dashboard, documents, case (100-character id and normal), search with result, settings, at 320, 375, 768, 1024, 1360 and 1920 px, light and dark; per page: horizontal scroll, elements past the viewport, clipped text; axe-core 4.14 (wcag2a/aa, 21a/aa, 22aa, best-practice) at 320 and 1360 in both themes.
2. Keyboard only: Tab through Documents (22 stops), skip link (Tab, Enter, Tab), 375 px menu (Enter, Space, Escape, Tab into links, focus after closing, hidden links while closed), widening the window with the menu open.
3. Modes: `prefers-reduced-motion`, OS dark scheme with nothing saved, saved `light` with OS dark, a junk saved value, forced-colors, print media (screenshot and PDF).
4. Theme: switch, log out, log in again; `/dashboard#cases`; back/forward through Search, Settings, Dashboard; Back after logout.
5. States: empty user (dashboard, documents, search, unknown case), cookies cleared mid-session (refetch and search), backend stopped (cached pages, search submit, reload, login), 200% and 400% zoom (680 and 340 px viewports).
6. XSS payloads in title, tag, case id, answer and passage; 150-character PDF filename; PDF upload, paste, worker, search, "Match n of N" and the `[1]` citation.

## Result

Defects T-D6-1 to T-D6-10 (see `docs/REQUIREMENTS.md`). Everything else passed: no CSP violations from the app (axe itself fetches the Google Fonts stylesheet to read its rules and trips `connect-src`; that is a tool artefact, not an app request), payloads render as text (0 images, 0 script elements, no dialogs, `window.__xss` undefined), reduced motion has zero animations, default stays white with an OS dark preference, saved choice wins, theme survives reload, logout and login, `aria-current` right, 401 mid-session returns to Login.

| File | What it shows |
|---|---|
| `mockup-dashboard-1360.jpg`, `mockup-search-1360.jpg` | The two mockups at 1360 px |
| `impl-dashboard-light-1360.jpg`, `impl-dashboard-dark-1360.jpg`, `impl-search-light-1360.jpg` | The app at 1360 px for comparison |
| `T-D6-1-search-320-overflow.jpg` | Search at 320 px with a long case id: the filter select is 1025 px wide, page scrolls sideways 794 px |
| `T-D6-2-documents-320-long-tag.jpg` | Documents at 320 px: 40-character tag chip sticks out (33 px page overflow) |
| `T-D6-6-backend-down-login.jpg` | Login with the backend stopped says "Invalid email or password" |
| `T-D6-8-print-view.jpg` | Print media: the sidebar and buttons still print |
| `skip-link-focused.jpg` | Skip link shown on first Tab |
| `forced-colors-dashboard.jpg`, `forced-colors-documents.jpg` | Forced-colors mode |
| `empty-dashboard.jpg`, `empty-documents.jpg`, `empty-search.jpg`, `case-not-found.jpg` | Empty and not-found states |
| `mid-session-401-redirect.jpg` | After cookies were cleared and Refresh Status clicked: back on Login |
| `backend-down-documents-cached.jpg`, `backend-down-search-submit.jpg`, `backend-down-reload-login.jpg` | Backend stopped |
| `xss-search-rendered-as-text.jpg` | Answer with `<img onerror>` shown as literal text |
| `upload-150-char-filename.jpg`, `flow-documents-ready.jpg`, `flow-search-match-n-of-N.jpg` | PDF + paste + search flow |
| `case-100-char-id-320.jpg`, `login-320.jpg`, `dark-dashboard-320.jpg`, `dark-documents-768.jpg`, `dark-search-375.jpg`, `settings-1024.jpg`, `dark-dashboard-1920.jpg` | Matrix samples |
