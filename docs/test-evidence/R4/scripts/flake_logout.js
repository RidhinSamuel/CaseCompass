// R4: the CI step "Browser click-through over HTTPS" (e2e/tests/tls.spec.ts) ends with
//   click 'Log out'; page.goto('/documents'); expect URL /login
// This loop repeats exactly that ending against the BUILT frontend behind nginx (TLS) and a real backend.
//   BASE=https://localhost:15443 N=100 LOGOUT_DELAY_MS=0 node flake_logout.js  [label]
// LOGOUT_DELAY_MS delays only the POST /api/auth/logout request in the browser (page.route), simulating a slow API;
// the server side can also be slowed with a delay proxy between nginx and the API (see README).
// WAIT_BEFORE_GOTO=1 waits for the /login URL before the goto (the test as it would be written without the race).
const { chromium } = require('playwright');
const BASE = process.env.BASE || 'https://localhost:15443';
const N = +(process.env.N || 100), DELAY = +(process.env.LOGOUT_DELAY_MS || 0), WAIT = process.env.WAIT_BEFORE_GOTO === '1';
const label = process.argv[2] || `delay${DELAY}${WAIT ? '-wait' : ''}`;
const pw = 'correct-horse-battery';
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const email = `flake-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`;
  {
    const ctx = await browser.newContext({ ignoreHTTPSErrors: true }); const p = await ctx.newPage();
    await p.goto(BASE + '/register');
    await p.getByLabel('Full Name').fill('Flake'); await p.getByLabel('Email Address').fill(email); await p.getByLabel('Password').fill(pw);
    await p.getByRole('button', { name: /create account|register|sign up/i }).click();
    await p.waitForURL(/dashboard/); await ctx.close();
  }
  let stuck = 0, aborted = 0, cookieAfter = 0; const rows = [];
  for (let i = 0; i < N; i++) {
    const ctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1200, height: 800 } }); const page = await ctx.newPage();
    const failed = [];
    page.on('requestfailed', (r) => { if (r.url().includes('/api/auth/logout')) failed.push(r.failure().errorText); });
    if (DELAY) await page.route('**/api/auth/logout', async (route) => { await new Promise((r) => setTimeout(r, DELAY)); await route.continue(); });
    await page.goto(BASE + '/login');
    await page.getByLabel('Email Address').fill(email); await page.getByLabel('Password').fill(pw);
    await page.getByRole('button', { name: /log ?in|sign in/i }).click();
    await page.waitForURL(/dashboard/);
    await page.goto(BASE + '/documents');
    await page.getByRole('button', { name: 'Log out' }).waitFor();
    await page.getByRole('button', { name: 'Log out' }).click();
    if (WAIT) await page.waitForURL(/\/login/, { timeout: 15000 }).catch(() => {});
    await page.goto(BASE + '/documents');
    let ok = true;
    try { await page.waitForURL(/\/login/, { timeout: 5000 }); } catch { ok = false; }
    const cookies = (await ctx.cookies()).filter((c) => c.name === 'cc_access' || c.name === 'cc_refresh').map((c) => c.name);
    if (!ok) stuck++; if (failed.length) aborted++; if (cookies.length) cookieAfter++;
    rows.push({ i, ok, url: page.url().replace(BASE, ''), logoutRequestFailed: failed, cookiesLeft: cookies });
    await ctx.close();
  }
  console.log(JSON.stringify({ label, N, logoutDelayMs: DELAY, waitBeforeGoto: WAIT, stuckOnDocuments: stuck, logoutRequestAborted: aborted, runsWithAuthCookiesLeft: cookieAfter }));
  require('fs').writeFileSync(`/var/tmp/r4/flake_${label}.json`, JSON.stringify(rows));
  await browser.close();
})();
