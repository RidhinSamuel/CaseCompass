# D14: logout flake in `tls.spec.ts`, and the end-to-end run against the real LLM (CC-044, CC-100, CC-101)

Run on 2026-12-23 in the sandbox. Services started by hand and stopped by pid afterwards: Postgres 16 + pgvector (system cluster), Redis (db 14), a private RabbitMQ node, uvicorn on :18001, the ingest worker, the Vite dev server on :5174 (proxying `/api`), a small delay proxy (`delay_proxy.js`). Own database `case_compass_d14` and queue `cc.d14`; dropped afterwards. Chromium 1243 from `/opt/pw-browsers`.

## 1. The flake (run 51188792542, head `8037c41`)

Symptom: in `tls.spec.ts` the test clicked "Log out" and called `page.goto('/documents')` at once; the URL stayed `/documents` for 30 s.

**Root cause: a race in the test, not in the frontend.** The click starts `POST /api/auth/logout`; the app signs out locally and navigates to `/login` only when that call returns. A `page.goto` issued right after the click starts a new page load that does not wait for the logout. If the server has not processed the logout yet, the old cookies are valid, `/api/auth/me` succeeds, and the protected page stays open. (The frontend code was read for other races and none was found: `Navbar.handleLogout`, the Redux `logout`, `ProtectedRoute`, the D6 unreachable-server handling, the 401-refresh logic, and the cookie clearing and CSRF check of `POST /auth/logout`. The logout call is not retried, and a failed call still signs out locally.)

How it was shown (browser: Chromium, test `e2e/tests/logout-loop.spec.ts`, each iteration a fresh browser context, register, log in, open `/documents`, click Log out, then `goto('/documents')`):

| Pattern | Logout response delayed by | Runs | Stayed on `/documents` (failure) |
|---|---|---|---|
| old test: click, then goto at once | none, 4 CPU-burner processes on 4 cores | 120 | **0** (the failure was not reproduced without added latency) |
| old test | 300 ms (Playwright route) | 10 | **10** |
| old test | 2000 ms (Playwright route) | 8 | **8** |
| old test | 500 ms (delay proxy `delay_proxy.js`) | 6 | **6** |
| new: wait for the logout response, then goto | none, 4 CPU burners | 120 | 0 |
| new | 300 ms, 4 CPU burners | 40 | 0 |
| new | 300 ms (route) | 10 | 0 |

(`logout-loops-result.txt` has the raw lines of the three 120/120/40 runs; the shorter runs were console output of the same spec and are recorded in the table only.)

So the failure needs the logout to be slower than the start of the next page load. A CI runner (TLS, nginx, a cold backend) can be that slow now and then; that is the likely trigger. It was not observed locally without added latency in 120 loops, so "the CI runner was slow" is an inference, not a measurement. A first idea, `fetch(..., {keepalive: true})` so a navigation cannot cancel the request, was tried and **reverted**: Chromium did not cancel the in-flight logout in these runs (the delay proxy received and forwarded it with and without `keepalive`), so it changed nothing measurable.

Fix (test only): `e2e/tests/helpers.ts` `logOut(page)` waits for the `204` from `POST /api/auth/logout` and for the app's redirect to `/login`; `tls.spec.ts` then checks both auth cookies are gone from the browser before opening the protected page; `journey.spec.ts` uses the same helper. No frontend change.

## 2. Live LLM (CC-044)

`scripts/e2e.sh --live`: no stub, the app's default endpoint, model default from config, dummy key `live-key-injected-by-the-network-proxy` (the sandbox network layer adds the real credential; no real key was read, printed or stored). `e2e-live-run1.txt`, `e2e-live-run2.txt`: both `E2E OK`. In the run 2 output: the first answer cites `[1, 3]` and `[3]` and states "6 months (from 25 March 2020 to 25 September 2020) and no more"; the figure question is answered "9% per annum, running from 26 September 2020 ... [1]"; the out-of-corpus question gets "I could not find that in your documents."; the repeated question returns the same answer (cache); user B gets the not-found sentence and a 404 on A's document; unauthenticated search is 401. LLM answer calls: 3 per run, 6 in total, plus 2 in the browser run (limit 25).

`playwright_run.js` (11 of 11 checks, `pw-output.txt`), real model, real API and worker:

| File | What was clicked | Result |
|---|---|---|
| `01-register.jpg` | Register form (user A) | Lands on the dashboard |
| `02-paste-form.jpg` | Documents > Paste text | Form filled, queued |
| `03-pdf-form.jpg` | Documents > Upload PDF (`samples/Meera_Raghavan_v_Coastline_Builders.pdf`) | Form filled, queued |
| `04-documents-ready.jpg` | Wait on the status badges | Both `ready` |
| `05-search-answer.jpg` | AI Search: "Did the COVID-19 pandemic excuse the whole delay in handing over possession?" | Real answer with `[1]` and `[3]`, five passages labelled "Match n of 5", the HELD paragraph is passage 3 |
| `06-logged-out.jpg` | Log out (waits for the 204), then open `/documents` | Redirected to the login form |
| `07-second-user-not-found.jpg` | Register user B, ask the same question | "I could not find that in your documents." |

What this does not show: the answer post-check `check_answer` replacing an answer. The live answers passed it (their figures are stated by the cited passages); its replacement paths are covered by unit tests with a stub model only.

## 3. CC-100 / CC-101 remainder

Nothing needs a real registry (none is used). CC-100: the `schedule` trigger can only fire from the default branch (`main`), whose `ci.yml` does not contain it yet (API: 0 schedule runs). CC-101: the dev compose is proven by the CI job "Docker • compose stack + API smoke" (success in run 51197802608); it was not started locally (images here predate D10 to D15, and rebuilding needs the blocked `ghcr.io` uv image).
