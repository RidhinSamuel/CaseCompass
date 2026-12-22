// A5 fix proof: Playwright (Chromium) against the running app. Usage:
//   NODE_PATH=/opt/node-tools/node_modules BASE=http://127.0.0.1:5173 API=http://127.0.0.1:8000 node run_a5_fix_browser.js
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const OUT = __dirname;
const BASE = process.env.BASE || 'http://127.0.0.1:5173';
const API = process.env.API || 'http://127.0.0.1:8000';
const CHROME = process.env.CHROME || '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome';
const log = [];
const check = (name, ok, extra = '') => { log.push({ name, ok, extra }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
const stamp = Date.now();
const PW = 'correct-horse-battery';

(async () => {
  // Part 1 (API script, 8 users + 1 account): parallel CORRECT logins must all succeed.
  const users = [];
  for (let i = 0; i < 8; i++) {
    const email = `a5fix-u${i}-${stamp}@example.com`;
    const r = await fetch(`${API}/api/auth/register`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email, password: PW }) });
    if (r.status !== 201) throw new Error('register failed ' + r.status);
    users.push(email);
  }
  const login = (email, pw) => fetch(`${API}/api/auth/login`, { method: 'POST', body: new URLSearchParams({ username: email, password: pw }) }).then((r) => r.status);
  const t0 = Date.now();
  const codes8 = await Promise.all(users.map((e) => login(e, PW)));
  check('8 different users log in correctly at the same instant from one IP: all 200', codes8.every((c) => c === 200), JSON.stringify(codes8) + ` in ${Date.now() - t0} ms`);
  const t1 = Date.now();
  const codes20 = await Promise.all(Array.from({ length: 20 }, () => login(users[0], PW)));
  check('20 parallel correct logins of ONE account: all 200', codes20.every((c) => c === 200), JSON.stringify(codes20) + ` in ${Date.now() - t1} ms`);
  const browser = await chromium.launch({ executablePath: CHROME, args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const p = await ctx.newPage();
  // Part 3 first: the per-IP lock-out of parts 1c and 2 would otherwise also stop this sign-in.
  // Part 3 (browser): sign in as another user, upload a PDF whose name contains NBSP.
  await p.goto(`${BASE}/login`);
  await p.getByLabel('Email address').fill(users[3]);
  await p.getByLabel('Password').fill(PW);
  await p.screenshot({ path: path.join(OUT, '02-login-form-correct-user.jpg'), type: 'jpeg', quality: 70 });
  await p.getByRole('button', { name: 'Sign In' }).click();
  await p.waitForURL(/dashboard/, { timeout: 20000 }).catch(() => {});
  check('a correct login from the login page works (dashboard)', /dashboard/.test(p.url()), p.url());
  await p.screenshot({ path: path.join(OUT, '03-dashboard-after-login.jpg'), type: 'jpeg', quality: 70 });
  await p.goto(`${BASE}/documents`);
  await p.getByRole('button', { name: /Upload PDF/i }).click().catch(() => {});
  await p.getByLabel(/Document Title/i).fill('NBSP name upload');
  await p.setInputFiles('#doc-file', { name: 'sale\u00a0agreement\u00a0copy.pdf', mimeType: 'application/pdf', buffer: fs.readFileSync(path.join(OUT, 'sample-sale-agreement.pdf')) });
  await p.screenshot({ path: path.join(OUT, '04-upload-form-nbsp-file-chosen.jpg'), type: 'jpeg', quality: 70, fullPage: true });
  await p.getByRole('button', { name: /Queue Ingestion Job/i }).click();
  await p.waitForTimeout(2500);
  await p.screenshot({ path: path.join(OUT, '05-after-upload-and-list.jpg'), type: 'jpeg', quality: 70, fullPage: true });
  const body = await p.locator('body').innerText();
  check('upload with a no-break-space name is accepted', /Document uploaded:/.test(body), (body.match(/Document uploaded[^\n]*/) || [''])[0]);
  const tok = await (await fetch(`${API}/api/auth/login`, { method: 'POST', body: new URLSearchParams({ username: users[3], password: PW }) })).json();
  const docs = await (await fetch(`${API}/api/documents`, { headers: { authorization: `Bearer ${tok.access_token}` } })).json();
  const names = docs.map((d) => d.source_filename);
  check('stored name has the no-break spaces replaced by plain spaces', names.includes('sale agreement copy.pdf'), JSON.stringify(names));
  // Part 2 (browser): 6 wrong logins from the login page still lock out.
  const victim = users[2];
  await p.goto(`${BASE}/login`);
  let txt = '';
  for (let i = 1; i <= 6; i++) {
    await p.getByLabel('Email address').fill(victim);
    await p.getByLabel('Password').fill(`wrong-password-${i}`);
    await p.getByRole('button', { name: 'Sign In' }).click();
    await p.locator('[class*=error], [role=alert], span').filter({ hasText: /Invalid|Too many/ }).first().waitFor({ timeout: 15000 });
    await p.waitForTimeout(600);
    txt = await p.locator('body').innerText();
    if (i === 5) check('5th wrong password still answers "Invalid credentials"', /Invalid credentials|Invalid email or password/.test(txt));
  }
  await p.screenshot({ path: path.join(OUT, '01-six-wrong-logins-locked.jpg'), type: 'jpeg', quality: 70, fullPage: true });
  check('6th wrong password: lock-out message with a wait time', /Too many/.test(txt) && /Try again in \d+ seconds/.test(txt), (txt.match(/Try again in \d+ seconds/) || [''])[0]);

  // The per-IP failure limit (5) is shared by every account on this IP, so wait for the window to pass.
  await new Promise((r) => setTimeout(r, 62000));
  const wrong = await Promise.all(Array.from({ length: 30 }, (_, i) => login(users[1], `wrong-${i}`)));
  const n401 = wrong.filter((c) => c === 401).length;
  check('30 parallel WRONG guesses at one account (after the window passed): at most 5 get 401, the rest 429', n401 <= 5 && wrong.every((c) => c === 401 || c === 429), `401 x${n401}, 429 x${wrong.filter((c) => c === 429).length}`);

  await browser.close();
  fs.writeFileSync(path.join(OUT, 'run_results.json'), JSON.stringify(log, null, 2));
  console.log(`${log.filter((l) => l.ok).length} of ${log.length} checks passed`);
})();
