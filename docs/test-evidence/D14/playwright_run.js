// D14 browser proof with the REAL Gemini model (copy of the D1 script, plus a logout step that waits for the
// logout response and a re-login): register, paste text, upload the sample PDF, wait for
// ready, ask the sample judgment question, check the answer and citations; a second user sees
// "I could not find that in your documents."
// Run from e2e/ (has playwright):  CHROME=/path/to/chrome node ../docs/test-evidence/D14/playwright_run.js
const { chromium } = require('playwright');
const path = require('path');
const OUT = path.resolve(__dirname);
const PDF = path.resolve(__dirname, '../../../samples/Meera_Raghavan_v_Coastline_Builders.pdf');
const BASE = process.env.BASE || 'http://localhost:5173';
const Q = 'Did the COVID-19 pandemic excuse the whole delay in handing over possession?';
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok, extra }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const password = 'correct-horse-battery';
  async function newUser(label) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
    const page = await ctx.newPage();
    const email = `d14-${label}-${Date.now()}@example.com`;
    await page.goto(`${BASE}/register`);
    await page.getByLabel('Full Name').fill(`D14 ${label}`);
    await page.getByLabel('Email Address').fill(email);
    await page.getByLabel('Password').fill(password);
    return { ctx, page, email };
  }
  const { page } = await newUser('a');
  const shot = (p, n) => p.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70, fullPage: true });
  await shot(page, '01-register');
  await page.getByRole('button', { name: /create|register|sign up/i }).click();
  await page.waitForURL(/dashboard/, { timeout: 20000 });
  check('register lands on dashboard', true);

  await page.goto(`${BASE}/documents`);
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Document Title/).fill('Pasted note');
  await page.getByLabel(/Case ID/).fill('D14-DEMO');
  await page.getByLabel(/Case Text Content/).fill('A short unrelated note: the lease requires the landlord to repair the roof within thirty days of written notice.');
  await shot(page, '02-paste-form');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();

  await page.getByRole('button', { name: 'Upload PDF' }).click();
  await page.getByLabel(/Document Title/).fill('Meera Raghavan v Coastline Builders');
  await page.getByLabel(/Case ID/).fill('D14-DEMO');
  await page.getByLabel(/PDF File/).setInputFiles(PDF);
  await shot(page, '03-pdf-form');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await page.waitForFunction(() => [...document.querySelectorAll('.badge')].filter((b) => b.textContent.trim() === 'ready').length >= 2, null, { timeout: 120000 });
  check('paste and PDF documents both reach ready', true);
  await shot(page, '04-documents-ready');

  await page.goto(`${BASE}/search`);
  await page.getByPlaceholder(/Ask a legal question/).fill(Q);
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/force majeure/i).first().waitFor({ timeout: 90000 });
  await page.waitForTimeout(1500);
  const bodyText = await page.locator('body').innerText();
  await shot(page, '05-search-answer');
  check('answer is not the stub text', !/FAKE-LLM-ANSWER/.test(bodyText));
  check('answer carries an inline [n] citation', /\[\d+\]/.test(bodyText));
  check('answer states the 6-month extension', /6 months|six months/i.test(bodyText));
  check('HELD paragraph shown as a retrieved passage', /force majeure clause protects the builder only/i.test(bodyText.replace(/\s+/g, ' ')));
  check('passages are labelled "Match n of 5" and no percentage is printed', /match 1 of 5/i.test(bodyText) && /match 3 of 5/i.test(bodyText) && !/relevance|\d+\.\d%/i.test(bodyText));
  check('"I could not find" is not shown for user A', !/I could not find that in your documents/.test(bodyText));

  // Logout on state, not timing: wait for the 204 and the redirect, then a protected page must redirect.
  const logoutResp = page.waitForResponse((r) => r.url().endsWith('/api/auth/logout') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Log out' }).click();
  check('logout answered 204', (await logoutResp).status() === 204);
  await page.waitForURL(/\/login/, { timeout: 15000 });
  await page.goto(`${BASE}/documents`);
  await page.waitForURL(/\/login/, { timeout: 15000 });
  check('after logout a protected page redirects to /login', true);
  await shot(page, '06-logged-out');

  const b = await newUser('b');
  await b.page.getByRole('button', { name: /create|register|sign up/i }).click();
  await b.page.waitForURL(/dashboard/, { timeout: 20000 });
  await b.page.goto(`${BASE}/search`);
  await b.page.getByPlaceholder(/Ask a legal question/).fill(Q);
  await b.page.getByRole('button', { name: 'Run Search' }).click();
  await b.page.getByText(/I could not find that in your documents/).waitFor({ timeout: 60000 });
  check('second user gets "I could not find that in your documents."', true);
  await shot(b.page, '07-second-user-not-found');

  console.log(JSON.stringify({ passed: results.filter((r) => r.ok).length, total: results.length }));
  await browser.close();
  process.exit(results.every((r) => r.ok) ? 0 : 1);
})();
