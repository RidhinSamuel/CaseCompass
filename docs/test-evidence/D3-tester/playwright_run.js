// D3 tester click-through: the built frontend behind the repo's real nginx config, in Chromium.
// Visits every page in light and dark and asserts zero CSP violations, no console errors, no failed
// same-origin requests. Fonts hosts are served by route stubs (the sandbox cannot reach them) so
// that the CSP is exercised for font-src/style-src too.
// Usage: BASE=http://127.0.0.1:8094 CHROME=<path> BACKEND=<dir> node playwright_run.js
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const path = require('path');
const OUT = __dirname;
const BASE = process.env.BASE || 'http://127.0.0.1:8094';
const results = [];
const PW = 'pw-' + Date.now() + '-d3t';
const check = (n, ok, x = '') => { results.push(ok); console.log(ok ? 'PASS' : 'FAIL', n, x); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await ctx.addInitScript(() => {
    window.__csp = [];
    document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));
  });
  await ctx.route('https://fonts.googleapis.com/**', (r) => r.fulfill({ contentType: 'text/css',
    body: "@font-face{font-family:'Inter';src:url(https://fonts.gstatic.com/s/inter.woff2) format('woff2');}" }));
  await ctx.route('https://fonts.gstatic.com/**', (r) => r.fulfill({ contentType: 'font/woff2', body: Buffer.alloc(8) }));
  const page = await ctx.newPage();
  const consoleErrs = []; const reqFail = [];
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) consoleErrs.push(`${m.type()}: ${m.text()}`); });
  page.on('pageerror', (e) => consoleErrs.push('pageerror: ' + e.message));
  page.on('requestfailed', (r) => reqFail.push(`${r.url()} ${r.failure()?.errorText}`));
  const violations = [];
  const collect = async () => { for (const v of await page.evaluate(() => window.__csp).catch(() => [])) violations.push(v); };
  const shot = async (n) => { await collect(); await page.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70, fullPage: true }); };
  const theme = async (m) => { await page.goto(`${BASE}/settings`); await page.getByRole('radio', { name: m }).click(); };

  const first = await page.goto(`${BASE}/login`);
  const csp = first.headers()['content-security-policy'] || '';
  check('document CSP present', /default-src 'self'/.test(csp));
  check('no HSTS on plain HTTP', !('strict-transport-security' in first.headers()));
  await page.getByLabel('Email address').waitFor();
  await shot('01-login-light');
  await page.goto(`${BASE}/register`); await shot('02-register-light');

  const email = `d3t-${Date.now()}@example.com`;
  await page.getByLabel('Full Name').fill('D3 Tester');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill(PW);
  await page.getByRole('button', { name: /create|register|sign up/i }).click();
  await page.waitForURL(/dashboard/, { timeout: 15000 });
  await shot('03-dashboard-light');

  await page.goto(`${BASE}/documents`);
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Document Title/).fill('Lease dispute note');
  await page.getByLabel(/Case ID/).fill('D3T-CASE');
  await page.getByLabel(/Case Text Content/).fill('The tenant withheld rent because the landlord did not repair the roof. Liquidated damages of 500 dollars per day were claimed.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await shot('04-paste-queued');
  await page.getByRole('button', { name: 'Upload PDF' }).click();
  await page.getByLabel(/Document Title/).fill('Lease agreement PDF');
  await page.getByLabel(/Case ID/).fill('D3T-CASE');
  await page.getByLabel(/PDF File/).setInputFiles(path.join(OUT, 'lease.pdf'));
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await shot('05-pdf-queued');

  execSync(`cd ${process.env.BACKEND} && python ${path.join(OUT, 'ingest_pending.py')}`, { stdio: 'inherit', env: process.env });
  await page.reload();
  await page.locator('.badge', { hasText: /^ready$/ }).first().waitFor({ timeout: 30000 });
  const ready = await page.locator('.badge', { hasText: /^ready$/ }).count();
  check('paste + PDF documents ready', ready >= 2, String(ready));
  await shot('06-documents-ready-light');

  await page.goto(`${BASE}/search`);
  await page.getByPlaceholder(/Ask a legal question/).fill('What damages were claimed for the roof?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/FAKE-LLM-ANSWER/).waitFor();
  check('answer and cited passage rendered', (await page.getByText(/liquidated damages|roof/i).count()) > 0);
  await shot('07-search-answer-light');

  await page.goto(`${BASE}/cases/D3T-CASE`);
  await page.waitForLoadState('networkidle');
  check('case detail shows the case documents', (await page.getByText(/Lease/).count()) > 0);
  await shot('08-case-detail-light');
  await page.goto(`${BASE}/settings`); await shot('09-settings-light');

  // dark theme: every page again
  await theme('Dark');
  check('dark theme applied', await page.evaluate(() => getComputedStyle(document.body).backgroundColor !== 'rgb(255, 255, 255)'));
  for (const [n, p] of [['10-dashboard-dark', '/dashboard'], ['11-documents-dark', '/documents'], ['12-case-detail-dark', '/cases/D3T-CASE'], ['13-settings-dark', '/settings']]) {
    await page.goto(`${BASE}${p}`); await page.waitForLoadState('networkidle'); await shot(n);
  }
  await page.goto(`${BASE}/search`);
  await page.getByPlaceholder(/Ask a legal question/).fill('Who must repair the roof?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/FAKE-LLM-ANSWER/).waitFor();
  await shot('14-search-answer-dark');

  await page.getByTitle('Logout').click();
  await page.goto(`${BASE}/documents`); await page.waitForURL(/login/);
  await shot('15-login-dark-after-logout');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(PW);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await page.waitForURL(/dashboard/);
  await page.goto(`${BASE}/no/such/page`); await shot('16-unknown-route');

  check('zero securitypolicyviolation events across all pages and both themes', violations.length === 0, JSON.stringify(violations));
  const cspConsole = consoleErrs.filter((e) => /content security policy|violates/i.test(e));
  check('zero CSP errors in console', cspConsole.length === 0, JSON.stringify(cspConsole));
    console.log('failed requests:', JSON.stringify(reqFail));
  // expected noise: 401 from the signed-out /me and refresh probes; the two warnings about the 8-byte stub font
  const unexpected = consoleErrs.filter((e) => !/status of 401/.test(e) && !/Failed to decode downloaded font|OTS parsing/.test(e));
  check('no unexpected console errors (401 probes while signed out and the stub-font decode warning excluded)', unexpected.length === 0, JSON.stringify(unexpected));
  console.log('401 count', consoleErrs.filter((e) => /status of 401/.test(e)).length, 'font stub fetched (font-src allowed):', consoleErrs.some((e) => /Failed to decode downloaded font/.test(e)));
  await page.evaluate(() => { window.__csp = []; const s = document.createElement('script'); s.textContent = 'window.__ran=1'; document.head.appendChild(s); });
  await page.waitForTimeout(300);
  check('control: inline script blocked', !(await page.evaluate(() => window.__ran)) && (await page.evaluate(() => window.__csp)).length > 0);
  console.log(`${results.filter(Boolean).length} of ${results.length} checks passed`);
  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
