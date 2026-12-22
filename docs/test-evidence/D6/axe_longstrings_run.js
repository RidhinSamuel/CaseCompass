// D6 follow-up evidence (fixes for tester defects T-D6-1..10): axe-core and long-string overflow checks on
// every page at 320 px and 1360 px, light and dark, against the built app behind the repo nginx config.
// A 100-character case id and a 40-character unbroken tag are created first (the API limits).
// Context uses bypassCSP ONLY so axe can be injected; the CSP itself is asserted by playwright_run.js.
// Usage: BASE=... CHROME=... AXE=<path to axe.min.js> node axe_longstrings_run.js
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.env.BASE || 'http://localhost:8186';
const AXE = fs.readFileSync(process.env.AXE, 'utf8');
const LONG_CASE = 'C-' + 'x'.repeat(98);
const LONG_TAG = 'a'.repeat(40);
let failures = 0;
const report = (name, ok, extra = '') => { if (!ok) failures++; console.log(ok ? 'PASS' : 'FAIL', name, extra); };

async function axeRun(page) {
  await page.addScriptTag({ content: AXE });
  return page.evaluate(async () => {
    const r = await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] } });
    return r.violations.map((v) => `${v.id}(${v.impact}) x${v.nodes.length}: ${v.nodes[0].target.join(' ')}`);
  });
}
async function check(page, label) {
  await page.waitForTimeout(900);
  const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  report(`no horizontal scroll: ${label}`, over <= 0, `overflow ${over}px`);
  const v = await axeRun(page);
  report(`axe zero violations: ${label}`, v.length === 0, JSON.stringify(v));
}
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const email = `d6ax-${Date.now()}@example.com`;
  const setup = await browser.newContext({ viewport: { width: 1360, height: 900 } });
  const sp = await setup.newPage();
  await sp.goto(`${BASE}/register`);
  await sp.getByLabel('Full Name').fill('Axe Tester');
  await sp.getByLabel('Email Address').fill(email);
  await sp.getByLabel('Password').fill('correct-horse-battery');
  await sp.getByRole('button', { name: /create|register|sign up/i }).click();
  await sp.waitForURL(/dashboard/);
  const post = (body) => sp.evaluate(async (b) => (await fetch('/api/documents', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) })).status, body);
  report('create doc with 100-char case id and 40-char tag', (await post({ title: 'Long id doc', raw_text: 'The landlord must repair the roof within thirty days of written notice.', case_id: LONG_CASE, tags: [LONG_TAG, 'lease'] })) < 300);
  report('create doc in a normal case', (await post({ title: 'Normal doc', raw_text: 'Rent is due on the first day of each month.', case_id: 'CASE-50' })) < 300);
  for (let i = 0; i < 60; i++) { // the real ingest worker is running in this run
    const st = await sp.evaluate(async () => (await (await fetch('/api/documents')).json()).map((d) => d.status));
    if (st.length === 2 && st.every((x) => x === 'ready')) break;
    await sp.waitForTimeout(2000);
  }
  const state = await setup.storageState();
  await setup.close();

  for (const width of [320, 1360]) {
    for (const theme of ['light', 'dark']) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, storageState: state, bypassCSP: true });
      await ctx.addInitScript((t) => localStorage.setItem('casecompass.theme', t), theme);
      const page = await ctx.newPage();
      const tag = `${width}-${theme}`;
      const nav = width < 800;
      const go = async (path) => { await page.goto(`${BASE}${path}`); };
      await go('/dashboard'); await page.getByRole('heading', { name: 'Recent documents' }).waitFor(); await check(page, `dashboard ${tag}`);
      await go('/documents'); await page.getByText('Long id doc').first().waitFor(); await check(page, `documents ${tag}`);
      await go(`/cases/${encodeURIComponent(LONG_CASE)}`); await page.locator('#case-docs-heading').waitFor(); await check(page, `case (100-char id) ${tag}`);
      await go('/cases/CASE-50'); await page.locator('#case-docs-heading').waitFor(); await check(page, `case (normal) ${tag}`);
      await go('/search'); await page.getByPlaceholder(/Ask a legal question/).waitFor();
      await page.locator('#case-filter').selectOption(LONG_CASE);
      await check(page, `search, long case selected ${tag}`);
      await page.getByPlaceholder(/Ask a legal question/).fill('Who must repair the roof?');
      await page.getByRole('button', { name: 'Run Search' }).click();
      await page.getByText(/FAKE-LLM-ANSWER/).waitFor(); await check(page, `search result ${tag}`);
      await go('/settings'); await page.getByText('Appearance').waitFor(); await check(page, `settings ${tag}`);
      if (nav) {
        const t = page.getByRole('button', { name: 'Menu' });
        await t.click(); await page.keyboard.press('Escape');
        report(`Escape returns focus to the Menu button ${tag}`, await page.evaluate(() => document.activeElement?.getAttribute('aria-label') === 'Menu'));
        await t.click();
        await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Documents', exact: true }).click();
        await page.waitForURL(/documents/);
        report(`following a menu link moves focus to <main> ${tag}`, await page.evaluate(() => document.activeElement?.id === 'main'));
      }
      await ctx.close();
      // signed out pages
      const out = await browser.newContext({ viewport: { width, height: 900 }, bypassCSP: true });
      await out.addInitScript((t) => localStorage.setItem('casecompass.theme', t), theme);
      const op = await out.newPage();
      await op.goto(`${BASE}/login`); await op.getByLabel('Email address').waitFor(); await check(op, `login ${tag}`);
      await op.goto(`${BASE}/register`); await op.getByLabel('Full Name').waitFor(); await check(op, `register ${tag}`);
      await out.close();
    }
  }
  // Backend-down behaviour is shown by switching the proxy target; see README.
  await browser.close();
  console.log(failures ? `${failures} FAILED` : 'all checks passed');
  process.exit(failures ? 1 : 0);
})();
