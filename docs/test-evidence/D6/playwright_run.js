// D6 evidence: click-through of the redesigned frontend (built with `npm run build`) behind the
// repository's real frontend/nginx.conf (CSP) in Chromium. Light, dark and 375 px mobile screenshots of
// every page; asserts zero Content-Security-Policy violations, no horizontal scroll, theme persistence.
// Usage: BASE=http://localhost:8186 CHROME=<chromium path> BACKEND=<backend dir> node playwright_run.js
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const path = require('path');
const OUT = __dirname;
const BASE = process.env.BASE || 'http://localhost:8186';
const PASSWORD = 'correct-horse-battery';
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
const violations = [];
const consoleCsp = [];

async function newCtx(browser, viewport) {
  const ctx = await browser.newContext({ viewport, colorScheme: 'dark' }); // OS says dark: the app must still start white
  await ctx.addInitScript(() => {
    window.__csp = [];
    document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));
  });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (/content security policy|violates the following/i.test(m.text())) consoleCsp.push(m.text()); });
  return { ctx, page };
}
const collect = async (page) => { for (const v of await page.evaluate(() => window.__csp).catch(() => [])) violations.push(v); };
const theme = (page) => page.evaluate(() => document.documentElement.getAttribute('data-theme'));
async function shot(page, name, widthLabel) {
  await page.waitForTimeout(900); // let the rise-in animation finish
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  check(`no horizontal scroll: ${name}`, overflow <= 0, `overflow ${overflow}px`);
  await collect(page);
  await page.screenshot({ path: `${OUT}/${name}.jpg`, type: 'jpeg', quality: 70, fullPage: true });
}
async function login(page, email) {
  await page.goto(`${BASE}/login`);
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await page.waitForURL(/dashboard/);
}
async function openNav(page, mobile) {
  if (mobile) {
    const t = page.getByRole('button', { name: 'Menu' });
    if ((await t.getAttribute('aria-expanded')) !== 'true') await t.click();
  }
}
async function goVia(page, label, mobile) { // click through the sidebar, as a user does
  await openNav(page, mobile);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: label, exact: true }).click();
}
async function tour(page, suffix, mobile) {
  const pages = [['dashboard', 'Dashboard', /dashboard$/], ['search', 'Search', /search/], ['documents', 'Documents', /documents/], ['settings', 'Settings', /settings/]];
  let n = 0;
  await goVia(page, 'Dashboard', mobile); await page.waitForURL(/dashboard/);
  await page.getByRole('heading', { name: 'Recent documents' }).waitFor();
  check(`${suffix}: sidebar marks Dashboard as current page`, (await page.locator('[aria-current="page"]').allTextContents()).join() === 'Dashboard');
  await shot(page, `${suffix}-dashboard`);
  await goVia(page, 'Cases', mobile); await page.getByRole('link', { name: /D6-DEMO/ }).first().waitFor();
  check(`${suffix}: Cases link marks Cases as current`, (await page.locator('[aria-current="page"]').allTextContents()).join() === 'Cases');
  await page.getByRole('link', { name: /D6-DEMO/ }).first().click();
  await page.waitForURL(/cases\/D6-DEMO/); await page.locator('#case-docs-heading').waitFor();
  await shot(page, `${suffix}-case-detail`);
  await goVia(page, 'Documents', mobile); await page.waitForURL(/documents/);
  await page.locator('.badge', { hasText: /^ready$/ }).first().waitFor();
  await shot(page, `${suffix}-documents`);
  await goVia(page, 'Search', mobile); await page.waitForURL(/search/);
  await page.getByPlaceholder(/Ask a legal question/).fill('What damages were claimed for the roof?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/FAKE-LLM-ANSWER/).waitFor();
  check(`${suffix}: search shows "Match n of N" and the passage text`, (await page.getByText(/Match 1 of/).count()) > 0 && (await page.getByText(/roof/i).count()) > 0);
  await shot(page, `${suffix}-search-result`);
  await goVia(page, 'Settings', mobile); await page.waitForURL(/settings/); await page.getByText('Appearance').waitFor();
  await shot(page, `${suffix}-settings`);
  await page.goto(`${BASE}/no-such-page`);
  await page.waitForURL(/dashboard/);
  check(`${suffix}: unknown URL redirects to the dashboard`, true);
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const email = `d6-${Date.now()}@example.com`;
  const { page } = await newCtx(browser, { width: 1280, height: 900 });

  const first = await page.goto(`${BASE}/login`);
  const h = first.headers();
  check('document has the CSP (fonts.googleapis.com style, fonts.gstatic.com font, nothing wider)', /default-src 'self'/.test(h['content-security-policy'] || '') && /style-src 'self' https:\/\/fonts\.googleapis\.com;/.test(h['content-security-policy']), h['content-security-policy']);
  await page.getByLabel('Email address').waitFor();
  check('first visit with an OS dark preference and nothing saved: white (light) theme', (await theme(page)) === 'light');
  await shot(page, 'light-login');
  await page.goto(`${BASE}/register`);
  await page.getByLabel('Full Name').waitFor();
  await shot(page, 'light-register');

  await page.getByLabel('Full Name').fill('D6 Tester');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: /create|register|sign up/i }).click();
  await page.waitForURL(/dashboard/, { timeout: 15000 });
  await page.getByText('Welcome back').waitFor();
  await shot(page, 'light-dashboard-empty');

  await goVia(page, 'Documents');
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Document Title/).fill('Lease dispute note');
  await page.getByLabel(/Case ID/).fill('D6-DEMO');
  await page.getByLabel('Tags (optional)').fill('lease');
  await page.keyboard.press('Enter');
  await page.getByLabel(/Case Text Content/).fill('The tenant withheld rent because the landlord did not repair the roof. Liquidated damages of 500 dollars per day were claimed.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await shot(page, 'light-documents-paste-queued');
  await page.getByRole('button', { name: 'Upload PDF' }).click();
  await page.getByLabel(/Document Title/).fill('Lease agreement PDF');
  await page.getByLabel(/Case ID/).fill('D6-DEMO');
  await page.getByLabel(/PDF File/).setInputFiles(path.join(OUT, 'lease.pdf'));
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  await shot(page, 'light-documents-pdf-queued');
  // No worker process in this run: run the worker's function once for the pending documents.
  execSync(`cd ${process.env.BACKEND} && python ${path.join(OUT, 'ingest_pending.py')}`, { stdio: 'inherit', env: process.env });
  await page.reload();
  await page.locator('.badge', { hasText: /^ready$/ }).nth(1).waitFor({ timeout: 30000 });
  check('both documents ready', (await page.locator('.badge', { hasText: /^ready$/ }).count()) >= 2);
  check('source badges (PDF upload, paste) shown', (await page.getByTestId('source-badge').count()) >= 2);

  await tour(page, 'light', false);

  // Theme: switch from the sidebar, assert it applies, persists over a reload, and Settings agrees.
  await page.getByRole('button', { name: /switch to dark theme/i }).click();
  check('sidebar button switches to dark', (await theme(page)) === 'dark');
  await page.reload(); await page.getByText('Welcome back').waitFor();
  check('dark theme persisted over a reload', (await theme(page)) === 'dark');
  check('localStorage holds the choice', (await page.evaluate(() => localStorage.getItem('casecompass.theme'))) === 'dark');
  await tour(page, 'dark', false);
  await page.getByRole('button', { name: 'Log out' }).click();
  await page.waitForURL(/login/);
  check('dark theme still applied on the login page after logout', (await theme(page)) === 'dark');
  await shot(page, 'dark-login');
  await page.goto(`${BASE}/register`); await page.getByLabel('Full Name').waitFor(); await shot(page, 'dark-register');
  await login(page, email);
  await goVia(page, 'Settings'); await page.getByRole('radio', { name: /light/i }).click();
  check('Settings radio switches back to light', (await theme(page)) === 'light');
  await page.getByRole('button', { name: 'Log out' }).click(); await page.waitForURL(/login/);
  await page.context().close();

  // Mobile, 375 px wide
  const m = await newCtx(browser, { width: 375, height: 812 });
  await m.page.goto(`${BASE}/login`);
  await m.page.getByLabel('Email address').waitFor();
  await shot(m.page, 'mobile-login');
  await m.page.goto(`${BASE}/register`); await m.page.getByLabel('Full Name').waitFor(); await shot(m.page, 'mobile-register');
  await login(m.page, email);
  await m.page.getByText('Welcome back').waitFor();
  const toggle = m.page.getByRole('button', { name: 'Menu' });
  check('mobile: menu button visible, links hidden until opened', (await toggle.isVisible()) && !(await m.page.getByRole('navigation', { name: 'Main' }).isVisible()));
  await toggle.focus(); await m.page.keyboard.press('Enter');
  check('mobile: menu opens from the keyboard', (await toggle.getAttribute('aria-expanded')) === 'true');
  await shot(m.page, 'mobile-menu-open');
  await m.page.keyboard.press('Escape');
  check('mobile: Escape closes the menu', (await toggle.getAttribute('aria-expanded')) === 'false');
  await tour(m.page, 'mobile', true);
  await m.page.getByRole('button', { name: 'Menu' }).click();
  await m.page.getByRole('button', { name: /switch to dark theme/i }).click();
  await m.page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Search', exact: true }).click();
  await m.page.getByPlaceholder(/Ask a legal question/).fill('What damages were claimed for the roof?');
  await m.page.getByRole('button', { name: 'Run Search' }).click();
  await m.page.getByText(/FAKE-LLM-ANSWER/).waitFor();
  await shot(m.page, 'mobile-dark-search-result');

  // reduced motion: all animation off
  const r = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: 'reduce' });
  const rp = await r.newPage();
  await rp.goto(`${BASE}/login`);
  const anim = await rp.evaluate(() => [document.body, ...document.querySelectorAll('.card')].map((e) => getComputedStyle(e).animationName).concat([getComputedStyle(document.body, '::before').animationName, getComputedStyle(document.body, '::after').animationName]));
  check('prefers-reduced-motion: no animation on cards or glows', anim.every((a) => a === 'none'), JSON.stringify(anim));

  check('zero securitypolicyviolation events during the whole click-through', violations.length === 0, JSON.stringify(violations));
  check('zero CSP errors in the browser console', consoleCsp.length === 0, JSON.stringify(consoleCsp));

  const failed = results.filter((x) => !x.ok);
  console.log(`${results.length - failed.length} of ${results.length} checks passed`);
  await browser.close();
  process.exit(failed.length ? 1 : 0);
})();
