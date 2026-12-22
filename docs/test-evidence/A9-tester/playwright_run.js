// Independent tester run for batch A9. Real Chromium via Playwright, through nginx -> uvicorn -> RabbitMQ -> worker.
// Run from e2e/:  CHROME=/path/to/chrome BASE=http://localhost:5198 node ../docs/test-evidence/A9-tester/playwright_run.js
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const OUT = path.resolve(__dirname);
const PDF = path.resolve(__dirname, '../../../samples/Meera_Raghavan_v_Coastline_Builders.pdf');
const BASE = process.env.BASE || 'http://localhost:5198';
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok, extra }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage();
  const seen = []; // every /api response the browser got
  page.on('response', (r) => { if (r.url().includes('/api/')) seen.push({ url: r.url().replace(BASE, ''), status: r.status(), rid: r.headers()['x-request-id'] || null }); });
  const shot = (n) => page.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 72, fullPage: false });
  const email = `ta9-${Date.now()}@example.com`;
  const password = 'Tester-Pass-91827';
  const QUESTION = 'What rate of compensation applies for delay?';

  await page.goto(`${BASE}/register`);
  await page.getByLabel('Full Name').fill('Tester Nine');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill(password);
  await shot('01-register-filled');
  await page.getByRole('button', { name: /create|register|sign up/i }).click();
  await page.waitForURL(/dashboard/, { timeout: 20000 });
  check('register lands on dashboard', true);
  await shot('02-dashboard-after-register');

  await page.getByTitle('Logout').click();
  await page.waitForURL(/login/, { timeout: 20000 });
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(password);
  await shot('03-login-filled');
  await page.getByRole('button', { name: 'Sign In' }).click();
  await page.waitForURL(/dashboard/);
  check('log in after register works', true);

  await page.goto(`${BASE}/documents`);
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Document Title/).fill('Pasted judgment (tester)');
  await page.getByLabel(/Case ID/).fill('TA9-DEMO');
  await page.getByLabel(/Case Text Content/).fill('The court held that the builder must pay compensation at nine percent per annum for delay in handing over possession. The force majeure clause covers only six months. UNIQUE-DOC-MARKER-ZEBRA-4471.');
  await shot('04-paste-text-form');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();

  await page.getByRole('button', { name: 'Upload PDF' }).click();
  await page.getByLabel(/Document Title/).fill('Meera Raghavan v Coastline Builders (PDF, tester)');
  await page.getByLabel(/Case ID/).fill('TA9-DEMO');
  await page.getByLabel(/PDF File/).setInputFiles(PDF);
  await shot('05-pdf-upload-form');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await page.waitForFunction(() => document.querySelectorAll('.badge').length > 0);
  await shot('06-documents-pending-or-processing');
  await page.waitForFunction(() => [...document.querySelectorAll('.badge')].filter((b) => b.textContent.trim() === 'ready').length >= 2, null, { timeout: 180000 });
  check('both documents reach ready via RabbitMQ and the worker', true);
  await shot('07-documents-ready');

  await page.goto(`${BASE}/search`);
  await page.getByPlaceholder(/Ask a legal question/).fill(QUESTION);
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/FAKE-LLM-ANSWER/).waitFor({ timeout: 60000 });
  check('search returns an answer and passages', (await page.getByText(/nine percent per annum/).count()) > 0);
  await shot('08-search-result');

  await page.getByTitle('Logout').click();
  await page.goto(`${BASE}/documents`);
  await page.waitForURL(/login/);
  await shot('09-logged-out-redirected-to-login');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await page.waitForURL(/dashboard/);
  check('log in again works', true);
  await shot('10-login-again-dashboard');

  // headers, as the browser's own HTTP client sees them through nginx
  const missing = seen.filter((s) => !s.rid);
  check('every /api response the browser saw has X-Request-ID', seen.length > 10 && missing.length === 0, `${seen.length} responses, ${new Set(seen.map((s) => s.rid)).size} distinct ids, ${missing.length} missing`);
  const probes = [];
  const probe = async (label, p, headers) => {
    const r = await page.request.get(`${BASE}${p}`, { headers, maxRedirects: 0 });
    const body = (await r.text()).slice(0, 60).replace(/\s+/g, ' ');
    probes.push({ label, path: p, status: r.status(), rid: r.headers()['x-request-id'] || '-', body });
    return r;
  };
  await probe('own request id echoed', '/api/auth/me', { 'X-Request-ID': 'tester-trace-001' });
  await probe('unknown API path (404)', '/api/nope', {});
  await probe('over-long id replaced', '/api/nope', { 'X-Request-ID': 'x'.repeat(200) });
  await probe('id with space replaced', '/api/nope', { 'X-Request-ID': 'a b' });
  for (const p of ['/metrics', '//metrics', '/api/../metrics', '/%6detrics', '/api/metrics', '/api/%2e%2e/metrics']) await probe('metrics via nginx', p, {});
  const echoed = probes[0].rid === 'tester-trace-001';
  check('client X-Request-ID echoed', echoed, probes[0].rid);
  check('over-long and spaced ids replaced by a generated id', probes[2].rid !== 'x'.repeat(200) && probes[2].rid.length === 32 && probes[3].rid.length === 32);
  const metricsProbes = probes.filter((p) => p.label === 'metrics via nginx');
  check('/metrics unreachable through nginx by any tried path', metricsProbes.every((p) => !/casecompass_http/.test(p.body) && p.status !== 200), metricsProbes.map((p) => `${p.path}=${p.status}`).join(' '));
  const rows = probes.map((p) => `<tr><td>${p.label}</td><td>${p.path}</td><td>${p.status}</td><td>${p.rid}</td><td>${p.body.replace(/</g, '&lt;')}</td></tr>`).join('');
  const rows2 = seen.slice(-12).map((s) => `<tr><td>${s.url}</td><td>${s.status}</td><td>${s.rid}</td></tr>`).join('');
  await page.setContent(`<body style="font:13px monospace;padding:12px"><h3>Generated by the script from real responses seen by Chromium through nginx (${BASE})</h3><h4>Probes</h4><table border=1 cellpadding=3><tr><th>probe</th><th>path</th><th>status</th><th>x-request-id</th><th>body start</th></tr>${rows}</table><h4>Last 12 /api responses the SPA received</h4><table border=1 cellpadding=3><tr><th>url</th><th>status</th><th>x-request-id</th></tr>${rows2}</table></body>`);
  await shot('11-observed-headers-table');
  fs.writeFileSync(`${OUT}/observed-headers.json`, JSON.stringify({ probes, apiResponses: seen.length, distinctIds: new Set(seen.map((s) => s.rid)).size }, null, 1));
  fs.writeFileSync(`${OUT}/run-meta.json`, JSON.stringify({ email, question: QUESTION, marker: 'UNIQUE-DOC-MARKER-ZEBRA-4471' }));
  console.log(JSON.stringify({ passed: results.filter((r) => r.ok).length, total: results.length }));
  await browser.close();
  process.exit(results.every((r) => r.ok) ? 0 : 1);
})();
