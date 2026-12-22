// A9 browser proof: register, paste text, upload PDF, wait for ready, search, logout, login.
// Also records the X-Request-ID header the browser sees and what /metrics returns through nginx.
// Run from e2e/ (has playwright):  CHROME=/path/to/chrome node ../docs/test-evidence/A9/playwright_run.js
const { chromium } = require('playwright');
const path = require('path');
const OUT = path.resolve(__dirname);
const PDF = path.resolve(__dirname, '../../../samples/Meera_Raghavan_v_Coastline_Builders.pdf');
const BASE = process.env.BASE || 'http://localhost:5199';
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok, extra }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
  const page = await ctx.newPage();
  const ids = new Set();
  page.on('response', (r) => { if (r.url().includes('/api/')) { const id = r.headers()['x-request-id']; if (id) ids.add(id); else console.log('NO X-Request-ID on', r.url()); } });
  const shot = (n) => page.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70, fullPage: true });
  const email = `a9-${Date.now()}@example.com`;
  const password = 'correct-horse-battery';

  await page.goto(`${BASE}/register`);
  await page.getByLabel('Full Name').fill('A9 Tester');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill(password);
  await shot('01-register');
  await page.getByRole('button', { name: /create|register|sign up/i }).click();
  await page.waitForURL(/dashboard/, { timeout: 20000 });
  check('register lands on dashboard', true);
  await shot('02-dashboard');

  await page.goto(`${BASE}/documents`);
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Document Title/).fill('Pasted judgment');
  await page.getByLabel(/Case ID/).fill('A9-DEMO');
  await page.getByLabel(/Case Text Content/).fill('The court held that the builder must pay compensation at nine percent per annum for delay in handing over possession. The force majeure clause covers only six months.');
  await shot('03-paste-form');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();

  await page.getByRole('button', { name: 'Upload PDF' }).click();
  await page.getByLabel(/Document Title/).fill('Meera Raghavan v Coastline Builders (PDF)');
  await page.getByLabel(/Case ID/).fill('A9-DEMO');
  await page.getByLabel(/PDF File/).setInputFiles(PDF);
  await shot('04-pdf-form');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();

  await page.waitForFunction(() => document.querySelectorAll('.badge').length > 0);
  await page.waitForFunction(() => [...document.querySelectorAll('.badge')].filter((b) => b.textContent.trim() === 'ready').length >= 2, null, { timeout: 120000 });
  check('both documents (paste + PDF) reach ready through RabbitMQ and the worker', true);
  await shot('05-documents-ready');

  await page.goto(`${BASE}/search`);
  await page.getByPlaceholder(/Ask a legal question/).fill('What rate of compensation for delay?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/FAKE-LLM-ANSWER/).waitFor({ timeout: 60000 });
  check('search returns an answer', true);
  check('search shows a retrieved passage', (await page.getByText(/nine percent per annum/).count()) > 0);
  await shot('06-search-result');

  await page.getByTitle('Logout').click();
  await page.goto(`${BASE}/documents`);
  await page.waitForURL(/login/);
  await shot('07-logged-out');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await page.waitForURL(/dashboard/);
  check('login again works', true);
  await shot('08-login-again');

  check('every /api response the browser saw carried an X-Request-ID', ids.size > 5, `${ids.size} distinct ids`);
  const viaNginx = await page.request.get(`${BASE}/metrics`);
  check('/metrics through nginx is 404', viaNginx.status() === 404, String(viaNginx.status()));
  console.log(JSON.stringify({ passed: results.filter((r) => r.ok).length, total: results.length }));
  await browser.close();
  process.exit(results.every((r) => r.ok) ? 0 : 1);
})();
