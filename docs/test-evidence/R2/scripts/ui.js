const { chromium } = require('playwright');
const fs = require('fs');
const AXE = fs.readFileSync('/tmp/claude-0/s/060320095342/scratchpad/axe/node_modules/axe-core/axe.min.js', 'utf8');
const BASE = 'http://localhost:5452';
const OUT = '/home/user/wt-retestR2/docs/test-evidence/R2';
const R = {};
const rec = (k, v) => { R[k] = v; console.log(k, JSON.stringify(v)); };
const EMAIL = 'ui@example.com', PW = 'Passw0rd!long1';
async function shot(page, name) { await page.screenshot({ path: `${OUT}/${name}.jpg`, type: 'jpeg', quality: 70 }); }
async function login(page) {
  await page.goto(BASE + '/login');
  await page.fill('#email', EMAIL); await page.fill('#password', PW);
  await page.getByRole('button', { name: /^(log in|login|sign in)/i }).click();
  await page.waitForURL(/dashboard/);
}
async function axeRun(page) {
  await page.evaluate(AXE.replace('//# sourceMappingURL=axe.min.js.map', ''));
  const res = await page.evaluate(async () => {
    const r = await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice'] } });
    return r.violations.map(v => ({ id: v.id, impact: v.impact, n: v.nodes.length, t: v.nodes.slice(0,2).map(n=>n.target.join(' ')) }));
  });
  return res;
}
const overflow = (page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const mode = process.argv[2] || 'matrix';
  if (mode === 'matrix') {
    for (const theme of ['light', 'dark']) for (const w of [320, 1360]) {
      const ctx = await browser.newContext({ viewport: { width: w, height: 900 } });
      await ctx.addInitScript((t) => { try { localStorage.setItem('casecompass.theme', t); } catch {} }, theme);
      const page = await ctx.newPage();
      const csp = []; page.on('console', m => { if (/Content Security Policy/i.test(m.text())) csp.push(m.text().slice(0,120)); });
      await login(page);
      const key = `${theme}-${w}`;
      const longCase = 'LONG-' + 'x'.repeat(95);
      const pages = [['dashboard', '/dashboard'], ['documents', '/documents'], ['case-long', '/cases/' + encodeURIComponent(longCase)], ['case-normal', '/cases/CASE-A'], ['search', '/search'], ['settings', '/settings']];
      for (const [name, url] of pages) {
        await page.goto(BASE + url); await page.waitForLoadState('networkidle'); await page.waitForTimeout(400);
        const ov = await overflow(page);
        const ax = await axeRun(page);
        rec(`${key}/${name}`, { overflow: ov, axe: ax.map(a => `${a.id}(${a.impact},${a.n})`) });
        if (name === 'documents' || name === 'search' || (name === 'dashboard' && theme === 'light')) await shot(page, `${name}-${theme}-${w}`);
      }
      // search with a result
      await page.goto(BASE + '/search'); await page.fill('textarea, input[type=text], input:not([type])', 'What is the interest on arrears? ' + Math.random());
      await page.getByRole('button', { name: /search|ask/i }).first().click();
      await page.waitForSelector('text=/Match 1 of/i', { timeout: 30000 }).catch(() => {});
      await page.waitForTimeout(500);
      rec(`${key}/search-result`, { overflow: await overflow(page), axe: (await axeRun(page)).map(a => `${a.id}(${a.impact},${a.n})`), text: (await page.locator('main').innerText()).slice(0, 200).replace(/\n/g, ' | ') });
      await shot(page, `search-result-${theme}-${w}`);
      // logout button name (T-D6-3)
      if (w === 1360 && theme === 'light') {
        const b = page.getByRole('button', { name: 'Log out' });
        rec('T-D6-3 button named "Log out"', await b.count());
        rec('T-D6-3 button named "Logout"', await page.getByRole('button', { name: 'Logout', exact: true }).count());
      }
      rec(`${key}/csp-violations`, csp);
      await ctx.close();
    }
  }
  await browser.close();
  fs.writeFileSync('/tmp/claude-0/s/060320095342/scratchpad/r2/ui_matrix.json', JSON.stringify(R, null, 1));
})();
