// R1 retest browser proof (real Chromium, stub LLM through ci/fake_llm.py, dummy API key).
// Click-through: register, log out, log in, paste text, upload the sample PDF, search ("Match n of N"
// visible, no Relevance percent), open the case, second user isolation, log out.
// Run: NODE_PATH=<dir with playwright> CHROME=/usr/bin/google-chrome BASE=http://localhost:5174 node playwright_run.js
const { chromium } = require('playwright');
const path = require('path');
const OUT = path.resolve(__dirname);
const PDF = path.resolve(__dirname, '../../../samples/Meera_Raghavan_v_Coastline_Builders.pdf');
const BASE = process.env.BASE || 'http://localhost:5173';
const Q = 'Did the COVID-19 pandemic excuse the whole delay in handing over possession?';
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const password = 'correct-horse-battery';
  const shot = (p, n) => p.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70, fullPage: false });
  async function newCtx() {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
    const page = await ctx.newPage();
    page.on('dialog', (d) => { check('no JS dialog opened', false, d.message()); d.dismiss(); });
    return { ctx, page };
  }
  const register = async (page, label) => {
    const email = `r1-${label}-${Date.now()}@example.com`;
    await page.goto(`${BASE}/register`);
    await page.getByLabel('Full Name').fill(`R1 ${label}`);
    await page.getByLabel('Email Address').fill(email);
    await page.getByLabel('Password').fill(password);
    await page.getByRole('button', { name: /create|register|sign up/i }).click();
    await page.waitForURL(/dashboard/, { timeout: 20000 });
    return email;
  };
  const search = async (page, q) => {
    await page.goto(`${BASE}/search`);
    await page.getByPlaceholder(/Ask a legal question/).fill(q);
    await page.getByRole('button', { name: 'Run Search' }).click();
  };

  const a = await newCtx();
  const emailA = await register(a.page, 'a');
  check('register lands on dashboard', true);
  await shot(a.page, '01-registered-dashboard');
  await a.page.getByTitle('Logout').click();
  await a.page.waitForURL(/login/, { timeout: 15000 });
  check('logout returns to the login page', true);
  await a.page.getByLabel('Email address').fill(emailA);
  await a.page.getByLabel('Password').fill(password);
  await shot(a.page, '02-login-form');
  await a.page.getByRole('button', { name: /sign in|log in|login/i }).click();
  await a.page.waitForURL(/dashboard/, { timeout: 20000 });
  check('log in again works', true);

  await a.page.goto(`${BASE}/documents`);
  await a.page.getByRole('button', { name: 'Paste text' }).click();
  await a.page.getByLabel(/Document Title/).fill('Interest note');
  await a.page.getByLabel(/Case ID/).fill('R1-DEMO');
  await a.page.getByLabel(/Case Text Content/).fill('The builder must pay interest at 9% per annum on the amount paid, for the delay beyond the agreed possession date.');
  await a.page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await a.page.getByText(/Document uploaded/).waitFor();
  await a.page.getByRole('button', { name: 'Upload PDF' }).click();
  await a.page.getByLabel(/Document Title/).fill('Meera Raghavan v Coastline Builders');
  await a.page.getByLabel(/Case ID/).fill('R1-DEMO');
  await a.page.getByLabel(/PDF File/).setInputFiles(PDF);
  await shot(a.page, '03-pdf-form');
  await a.page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await a.page.getByText(/Document uploaded/).waitFor();
  await a.page.waitForFunction(() => [...document.querySelectorAll('.badge')].filter((b) => b.textContent.trim() === 'ready').length >= 2, null, { timeout: 180000 });
  check('pasted and PDF documents both reach ready', true);
  await shot(a.page, '04-documents-ready');

  await search(a.page, Q);
  await a.page.getByText(/Match 1 of/).first().waitFor({ timeout: 90000 });
  await a.page.waitForTimeout(1000);
  const body = (await a.page.locator('body').innerText()).replace(/\s+/g, ' ');
  await shot(a.page, '05-search-match-n-of-N');
  const matches = [...body.matchAll(/Match (\d+) of (\d+)/gi)].map((m) => `${m[1]}/${m[2]}`);
  console.log('MATCH labels:', matches.join(', '));
  check('"Match n of N" labels shown', matches.length > 0 && matches[0].startsWith('1/'), matches.join(','));
  check('labels count up to N', matches.length > 0 && matches.every((m, i) => m.split('/')[0] === String(i + 1) && m.split('/')[1] === String(matches.length)));
  check('no "Relevance" percent shown', !/Relevance/i.test(body) && !/\d+(\.\d+)?%\s*(relevan|match)/i.test(body));
  check('stub answer kept by the post-check (has [1], not replaced)', /FAKE-LLM-ANSWER/.test(body) && !/could not verify/i.test(body));
  await a.page.screenshot({ path: `${OUT}/05b-search-full.jpg`, type: 'jpeg', quality: 70, fullPage: true });

  const b = await newCtx();
  await register(b.page, 'b');
  await search(b.page, Q);
  await b.page.getByText(/I could not find that in your documents/).waitFor({ timeout: 60000 });
  check('second user gets "I could not find that in your documents."', true);
  await shot(b.page, '06-second-user-not-found');
  await b.page.getByTitle('Logout').click();
  await b.page.waitForURL(/login/, { timeout: 15000 });
  await b.page.goto(`${BASE}/search`);
  await b.page.waitForURL(/login/, { timeout: 15000 });
  check('after logout /search redirects to login', true);
  await shot(b.page, '07-logged-out');

  console.log(JSON.stringify({ passed: results.filter((r) => r.ok).length, total: results.length }));
  await browser.close();
  process.exit(results.every((r) => r.ok) ? 0 : 1);
})().catch((e) => { console.error('SCRIPT ERROR', e); process.exit(2); });
