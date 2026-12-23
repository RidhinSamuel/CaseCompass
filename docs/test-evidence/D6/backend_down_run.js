// T-D6-6 evidence: with the API stopped, Login says "Cannot reach the server", and a reload of a signed-in
// session keeps the session (Retry), then works once the API is back. START_API / STOP_API are shell commands.
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const BASE = process.env.BASE || 'http://localhost:8186';
const OUT = __dirname; let bad = 0;
const ok = (n, c, x = '') => { if (!c) bad++; console.log(c ? 'PASS' : 'FAIL', n, x); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const page = await (await browser.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
  const email = `d6down-${Date.now()}@example.com`;
  await page.goto(`${BASE}/register`);
  await page.getByLabel('Full Name').fill('Down Tester'); await page.getByLabel('Email Address').fill(email); await page.getByLabel('Password').fill('correct-horse-battery');
  await page.getByRole('button', { name: /create|register|sign up/i }).click(); await page.waitForURL(/dashboard/);
  execSync(process.env.STOP_API); await new Promise((r) => setTimeout(r, 1000));
  await page.goto(`${BASE}/documents`);
  const alert = await page.getByRole('alert').first().textContent({ timeout: 15000 });
  ok('reload with the API down shows "Cannot reach the server" and a Retry button, URL stays /documents', /cannot reach the server/i.test(alert) && /documents/.test(page.url()) && await page.getByRole('button', { name: 'Retry' }).isVisible(), alert);
  await page.screenshot({ path: `${OUT}/backend-down-reload.jpg`, type: 'jpeg', quality: 70 });
  execSync(process.env.START_API); await new Promise((r) => setTimeout(r, 5000));
  await page.getByRole('button', { name: 'Retry' }).click();
  await page.getByRole('heading', { name: 'Documents', exact: true }).waitFor({ timeout: 15000 });
  ok('after the API is back, Retry restores the signed-in session (no login needed)', /documents/.test(page.url()) && await page.getByRole('navigation', { name: 'Main' }).isVisible());
  await page.getByRole('button', { name: 'Log out' }).click(); await page.waitForURL(/login/);
  execSync(process.env.STOP_API); await new Promise((r) => setTimeout(r, 1000));
  await page.getByLabel('Email address').fill(email); await page.getByLabel('Password').fill('correct-horse-battery');
  await page.getByRole('button', { name: 'Sign In' }).click();
  const msg = await page.getByRole('alert').textContent({ timeout: 15000 });
  ok('login with the API down says "Cannot reach the server, try again."', /cannot reach the server/i.test(msg) && !/invalid/i.test(msg), msg);
  await page.screenshot({ path: `${OUT}/backend-down-login.jpg`, type: 'jpeg', quality: 70 });
  execSync(process.env.START_API); await new Promise((r) => setTimeout(r, 5000));
  await page.getByLabel('Password').fill('wrong-password-xx'); await page.getByRole('button', { name: 'Sign In' }).click();
  await page.waitForFunction(() => /invalid email or password/i.test(document.querySelector('[role=alert]')?.textContent || ''), null, { timeout: 15000 }).catch(() => {});
  const m2 = await page.getByRole('alert').textContent(); ok('wrong password with the API up shows the server message (not "Cannot reach")', /invalid/i.test(m2) && !/cannot reach/i.test(m2), m2);
  await browser.close(); process.exit(bad ? 1 : 0);
})();
