// A5 tester: physical browser run (Playwright, Chromium, tracing off) against the running app.
// Usage: NODE_PATH=/opt/node-tools/node_modules BASE=http://127.0.0.1:5766 node run_a5_browser.js
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const OUT = __dirname;
const BASE = process.env.BASE || 'http://127.0.0.1:5766';
const CHROME = process.env.CHROME || '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome';
const log = [];
const check = (name, ok, extra = '') => { log.push({ name, ok, extra }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, args: ['--no-sandbox'] }); // no tracing is started
  const mk = async () => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    return { ctx, page: await ctx.newPage() };
  };
  const shot = (page, n) => page.screenshot({ path: path.join(OUT, `${n}.jpg`), type: 'jpeg', quality: 70, fullPage: true });
  const stamp = Date.now();
  const A = { email: `a5-alice-${stamp}@example.com`, pw: 'correct-horse-battery' };
  const B = { email: `a5-bob-${stamp}@example.com`, pw: 'another-long-passphrase' };

  // 1. Register user A (the app logs the user in afterwards)
  let a = await mk();
  await a.page.goto(`${BASE}/register`);
  await a.page.getByLabel('Full Name').fill('Alice Advocate');
  await a.page.getByLabel('Email Address').fill(A.email);
  await a.page.getByLabel('Password').fill(A.pw);
  await shot(a.page, '01-register-form-filled');
  await a.page.getByRole('button', { name: /create|register|sign up/i }).click();
  await a.page.waitForURL(/dashboard/, { timeout: 20000 }).catch(() => {});
  check('register logs the new user in and shows the dashboard', /dashboard/.test(a.page.url()), a.page.url());
  await shot(a.page, '02-after-register-dashboard');
  await a.ctx.close();

  // 2. Lockout: a fresh browser (no cookies) fails the login 6 times from the login page
  a = await mk();
  const p = a.page;
  let dialogs = 0;
  p.on('dialog', async (d) => { dialogs++; await d.dismiss(); });
  await p.goto(`${BASE}/login`);
  const tryLogin = async (pw) => {
    await p.getByLabel('Email address').fill(A.email);
    await p.getByLabel('Password').fill(pw);
    await p.getByRole('button', { name: 'Sign In' }).click();
    await p.locator('[class*=error], [role=alert], span').filter({ hasText: /Invalid|Too many/ }).first().waitFor({ timeout: 15000 });
    await sleep(500);
    return (await p.locator('body').innerText());
  };
  let txt = '';
  for (let i = 1; i <= 6; i++) {
    txt = await tryLogin(`wrong-password-${i}`);
    if (i === 1) { await shot(p, '03-login-first-wrong-password'); check('1st wrong password: invalid-credentials message', /Invalid credentials|Invalid email or password/.test(txt)); }
    if (i === 5) check('5th wrong password still answers 401 (limit is 5 failures)', /Invalid credentials|Invalid email or password/.test(txt));
  }
  await shot(p, '04-login-locked-after-6-failures');
  const m = txt.match(/Try again in (\d+) seconds/);
  check('6th attempt shows the lockout message with a wait time', /Too many/.test(txt) && !!m, m ? m[0] : txt.slice(0, 200));
  // The right password is still refused while locked
  txt = await tryLogin(A.pw);
  await shot(p, '05-login-right-password-refused-while-locked');
  check('right password is refused while locked (not logged in)', /Too many/.test(txt) && !/dashboard/.test(p.url()), p.url());
  const wait = (m ? parseInt(m[1], 10) : 60) + 3;
  console.log(`waiting ${wait}s for the lockout window to pass`);
  await sleep(wait * 1000);
  txt = await tryLogin(A.pw).catch(() => '');
  await p.waitForURL(/dashboard/, { timeout: 15000 }).catch(() => {});
  await shot(p, '06-login-success-after-wait');
  check('after the wait the right password logs in', /dashboard/.test(p.url()), p.url());

  // 3. Documents: paste text, upload a normal PDF, a hostile one, a path-name one
  await p.goto(`${BASE}/documents`);
  await p.getByLabel(/Document Title/).waitFor();
  await p.getByLabel(/Document Title/).fill('Pasted sale note');
  await p.getByLabel(/Case ID/).fill('A5-CASE');
  await p.getByRole('button', { name: 'Paste text' }).click();
  await p.getByLabel(/Case Text Content/).fill('The builder shall pay compensation at nine percent per annum for delay in possession of the flat.');
  await p.locator('form button[type=submit]').click(); // "Queue Ingestion Job"
  await p.getByText(/Document uploaded|uploaded!/i).first().waitFor({ timeout: 15000 }).catch(() => {});
  await shot(p, '07-paste-text-accepted');
  check('pasted text accepted', /Document uploaded|Document created|uploaded!/i.test(await p.locator('body').innerText()));

  const upload = async (title, file, shotName, expectOk) => {
    await p.getByLabel(/Document Title/).fill(title);
    await p.getByLabel(/Case ID/).fill('A5-CASE');
    await p.getByRole('button', { name: 'Upload PDF' }).click();
    await p.locator('#doc-file').setInputFiles(file);
    await p.locator('form button[type=submit]').click();
    await p.locator('text=/uploaded|failed|Only|invalid|could not|cannot|not a|corrupt/i').first().waitFor({ timeout: 20000 }).catch(() => {});
    await sleep(800);
    await shot(p, shotName);
    return p.locator('body').innerText();
  };
  const goodPdf = fs.readFileSync(path.join(OUT, 'sample-sale-agreement.pdf'));
  let body = await upload('Normal sale agreement', { name: 'sample-sale-agreement.pdf', mimeType: 'application/pdf', buffer: goodPdf }, '08-upload-normal-pdf', true);
  check('normal PDF accepted', /Document uploaded/.test(body), (body.match(/Document uploaded[^\n]*/) || [''])[0]);
  body = await upload('Garbage bytes named pdf', { name: 'broken.pdf', mimeType: 'application/pdf', buffer: Buffer.from('this is not a pdf at all \u0000\u0001\u0002 random garbage '.repeat(40)) }, '09-upload-garbage-bytes-named-pdf', false);
  check('garbage bytes named .pdf are refused with a readable message', /Upload failed/.test(body), (body.match(/Upload failed[^\n]*/) || [''])[0]);
  body = await upload('Hostile path name', { name: '../../etc/passwd.pdf', mimeType: 'application/pdf', buffer: goodPdf }, '10-upload-path-name', true);
  check('PDF named ../../etc/passwd.pdf is accepted', /Document uploaded/.test(body));
  body = await upload('Hostile markup name', { name: '<script>alert(1)</script>.pdf', mimeType: 'application/pdf', buffer: goodPdf }, '11-upload-markup-name', true);
  check('PDF named <script>alert(1)</script>.pdf is accepted and no alert dialog fired', /Document uploaded/.test(body) && dialogs === 0, `dialogs=${dialogs}`);

  // What was stored? (own list, same session cookies)
  const docs = await p.evaluate(async () => (await fetch('/api/documents')).json());
  const names = docs.map((d) => d.source_filename).filter(Boolean);
  console.log('stored source_filename values:', JSON.stringify(names));
  check('stored file names have no path parts', names.every((n) => !/[\\/]/.test(n)) && names.includes('passwd.pdf'), JSON.stringify(names));
  // wait until ingestion finished
  for (let i = 0; i < 60; i++) {
    const st = await p.evaluate(async () => (await (await fetch('/api/documents')).json()).map((d) => d.status));
    if (st.every((s) => s === 'ready' || s === 'failed')) break;
    await sleep(2000);
  }
  await p.goto(`${BASE}/documents`);
  await p.getByText('Normal sale agreement').first().waitFor({ timeout: 15000 });
  await sleep(1000);
  await shot(p, '12-documents-list-statuses-and-stored-names');

  // 4. Search
  await p.goto(`${BASE}/search`);
  await p.getByPlaceholder(/Ask a legal question/).fill('What compensation must the builder pay for delay in possession?');
  await p.locator('form button[type=submit]').click();
  await p.locator('text=/sale|compensation/i').first().waitFor({ timeout: 60000 }).catch(() => {});
  await sleep(2000);
  await shot(p, '13-search-results');
  const sbody = await p.locator('body').innerText();
  check('search shows passages of the user\'s own documents', /compensation/i.test(sbody));

  // 5. Second browser context: user B opens user A's data
  const docA = docs.find((d) => d.title === 'Normal sale agreement');
  const b = await mk();
  await b.page.goto(`${BASE}/register`);
  await b.page.getByLabel('Full Name').fill('Bob Barrister');
  await b.page.getByLabel('Email Address').fill(B.email);
  await b.page.getByLabel('Password').fill(B.pw);
  await b.page.getByRole('button', { name: /create|register|sign up/i }).click();
  await b.page.waitForURL(/dashboard/, { timeout: 20000 }).catch(() => {});
  check('user B registered and logged in (second browser context)', /dashboard/.test(b.page.url()), b.page.url());
  await b.page.goto(`${BASE}/cases/A5-CASE`);
  await b.page.getByText(/not found/i).first().waitFor({ timeout: 15000 }).catch(() => {});
  await shot(b.page, '14-user-B-opens-user-A-case-url');
  check("B opening A's case URL sees 'Case not found'", /Case not found/i.test(await b.page.locator('body').innerText()));
  const r = await b.page.goto(`${BASE}/api/documents/${docA.id}`);
  await shot(b.page, '15-user-B-opens-user-A-document-api-url');
  const rb = await r.text();
  check("B opening A's document URL gets 404 'Document not found' and none of A's data", r.status() === 404 && /Document not found/.test(rb) && !/Normal sale agreement|compensation/.test(rb), `${r.status()} ${rb.slice(0, 80)}`);
  await b.page.goto(`${BASE}/documents`);
  await sleep(1500);
  await shot(b.page, '16-user-B-documents-list-empty');
  const bdocs = await b.page.evaluate(async () => (await fetch('/api/documents')).json());
  check('B document list is empty', Array.isArray(bdocs) && bdocs.length === 0, JSON.stringify(bdocs).slice(0, 80));
  await b.page.goto(`${BASE}/search`);
  await b.page.getByPlaceholder(/Ask a legal question/).fill('What compensation must the builder pay for delay in possession?');
  await b.page.locator('form button[type=submit]').click();
  await sleep(4000);
  await shot(b.page, '17-user-B-search-finds-nothing-of-A');
  check("B's search never shows A's text", !/nine percent/i.test(await b.page.locator('body').innerText()));

  fs.writeFileSync(path.join(OUT, 'run_results.json'), JSON.stringify(log, null, 2));
  const failed = log.filter((x) => !x.ok);
  console.log(`${log.length - failed.length}/${log.length} checks passed`);
  await browser.close();
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
