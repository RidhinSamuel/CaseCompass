// D3 evidence: click-through of the built frontend behind the real frontend/nginx.conf (CSP, HSTS
// gating) in Chromium. Asserts zero Content-Security-Policy violations while the app is used.
// Usage: BASE=http://localhost:8081 CHROME=<chromium path> BACKEND=<backend dir> node playwright_run.js
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const path = require('path');
const OUT = __dirname;
const BASE = process.env.BASE || 'http://localhost:8081';
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
  await ctx.addInitScript(() => {
    window.__csp = [];
    document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));
  });
  const page = await ctx.newPage();
  const consoleCsp = [];
  page.on('console', (m) => { if (/content security policy|violates the following/i.test(m.text())) consoleCsp.push(m.text()); });
  const cspSeen = async () => (await page.evaluate(() => window.__csp).catch(() => [])) ;
  const shot = (n) => page.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70, fullPage: true });
  const violations = [];
  const collect = async () => { for (const v of await cspSeen()) violations.push(v); };

  const first = await page.goto(`${BASE}/login`);
  const h = first.headers();
  check('document has a CSP with default-src self', /default-src 'self'/.test(h['content-security-policy'] || ''), h['content-security-policy']);
  check('no HSTS over plain HTTP', !('strict-transport-security' in h));
  await page.getByLabel('Email address').waitFor();
  await shot('01-login');

  const email = `d3-${Date.now()}@example.com`;
  await page.goto(`${BASE}/register`);
  await page.getByLabel('Full Name').fill('D3 Tester');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill('correct-horse-battery');
  await page.getByRole('button', { name: /create|register|sign up/i }).click();
  await page.waitForURL(/dashboard/, { timeout: 15000 });
  await collect(); await shot('02-dashboard-after-register');

  await page.goto(`${BASE}/documents`);
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Document Title/).fill('Lease dispute note');
  await page.getByLabel(/Case ID/).fill('D3-DEMO');
  await page.getByLabel(/Case Text Content/).fill('The tenant withheld rent because the landlord did not repair the roof. Liquidated damages of 500 dollars per day were claimed.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await shot('03-paste-queued');

  await page.getByRole('button', { name: 'Upload PDF' }).click();
  await page.getByLabel(/Document Title/).fill('Lease agreement PDF');
  await page.getByLabel(/Case ID/).fill('D3-DEMO');
  await page.getByLabel(/PDF File/).setInputFiles(path.join(OUT, 'lease.pdf'));
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await collect(); await shot('04-pdf-queued');

  // No RabbitMQ in this run: run the worker's function once for the pending documents.
  execSync(`cd ${process.env.BACKEND} && python ${path.join(OUT, 'ingest_pending.py')}`, { stdio: 'inherit', env: process.env });
  await page.getByRole('button', { name: /refresh|reload/i }).first().click().catch(() => {});
  await page.reload();
  await page.locator('.badge', { hasText: /^ready$/ }).first().waitFor({ timeout: 30000 });
  const ready = await page.locator('.badge', { hasText: /^ready$/ }).count();
  check('both documents ready in the list', ready >= 2, String(ready));
  await shot('05-documents-ready');

  await page.goto(`${BASE}/search`);
  await page.getByPlaceholder(/Ask a legal question/).fill('What damages were claimed for the roof?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/FAKE-LLM-ANSWER/).waitFor();
  check('search shows a cited passage', (await page.getByText(/liquidated damages|roof/i).count()) > 0);
  await collect(); await shot('06-search-result');

  await page.getByTitle('Logout').click();
  await page.goto(`${BASE}/documents`);
  await page.waitForURL(/login/);
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill('correct-horse-battery');
  await page.getByRole('button', { name: 'Sign In' }).click();
  await page.waitForURL(/dashboard/);
  await collect(); await shot('07-login-again');

  check('zero securitypolicyviolation events during the click-through', violations.length === 0, JSON.stringify(violations));
  check('zero CSP errors in the browser console', consoleCsp.length === 0, JSON.stringify(consoleCsp));

  // Control: the policy is really enforced (an injected inline script and a foreign image are blocked).
  await page.evaluate(() => {
    window.__csp = [];
    const s = document.createElement('script'); s.textContent = 'window.__ran = true'; document.head.appendChild(s);
    const i = new Image(); i.src = 'https://example.com/x.png'; document.body.appendChild(i);
  });
  await page.waitForTimeout(500);
  const ctl = await cspSeen();
  check('control: inline script is blocked by the CSP', !(await page.evaluate(() => window.__ran)) && ctl.some((v) => v.startsWith('script-src')), JSON.stringify(ctl));
  check('control: foreign image is blocked by the CSP', ctl.some((v) => v.startsWith('img-src')));

  const failed = results.filter((r) => !r.ok);
  console.log(`${results.length - failed.length} of ${results.length} checks passed`);
  await browser.close();
  process.exit(failed.length ? 1 : 0);
})();
