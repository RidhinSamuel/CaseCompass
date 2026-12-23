# A5 fix: browser and API proof (T-A5-3, T-A5-1, T-A5-6)

Run on 2026-12-22 by the A5 developer. Script: `run_a5_fix_browser.js` (Playwright, Chromium). Result: `run_results.json` (8 of 8 checks passed).
Stack: this branch, one `uvicorn` process on Postgres 16 (login limit 5 per minute, the default), Vite dev server for the UI. RabbitMQ was not running, so the uploaded document stays `PENDING` (it is saved and would be queued later); that does not matter for what is shown here. No Redis (limits counted in process).

| Check | Result |
|---|---|
| 8 different users log in correctly at the same instant from one IP | all 8 `200` (715 ms) |
| 20 parallel correct logins of ONE account | all 20 `200`; they run one after the other, so this took 6.6 s (about 0.33 s of bcrypt each) |
| 30 parallel WRONG guesses at one account | exactly 5 `401`, 25 `429` |
| Browser: 6 wrong passwords from the login page | 5th still "Invalid credentials", 6th the lock-out message with a wait time (`01-...jpg`) |
| Browser: correct login, then upload of a PDF whose name has no-break spaces | dashboard (`02`, `03`), upload accepted, list shows `sale agreement copy.pdf` with plain spaces (`04`, `05`) |

Order matters: the failure limit per IP (5) is shared by every account on that IP, so the script does the browser sign-in and upload first, then the lock-out, and waits 62 s before the API burst of wrong guesses.

Re-run: start the API and the Vite server (`VITE_PROXY_TARGET` default `http://localhost:8000`), then `NODE_PATH=/opt/node-tools/node_modules BASE=http://127.0.0.1:5173 API=http://127.0.0.1:8000 node run_a5_fix_browser.js` (about 2 minutes). The API needs `CORS_ORIGINS` to include the Vite origin and `REGISTER_RATE_LIMIT_PER_MINUTE=100`.
