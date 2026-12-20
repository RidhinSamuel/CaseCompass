// Tester (B1) browser walkthrough with Playwright (Chromium): log in, upload the sample PDF, ask
// the same question twice, reword it, ask a negated question, then freeze Redis and ask again.
// Records the /api/search responses (cache field, X-Cache header, time) seen by the browser.
// Usage: node browser_check.js FRONTEND_URL EMAIL PASSWORD OUT_DIR REDIS_PID
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const [base, email, password, out, redisPid] = process.argv.slice(2);
const pdf = path.resolve(__dirname, '../../../samples/Meera_Raghavan_v_Coastline_Builders.pdf');
const log = [];

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const shot = async (name) => {
    await page.screenshot({ path: path.join(out, name + '.jpg'), type: 'jpeg', quality: 70, fullPage: false });
  };
  page.on('response', async (r) => {
    if (r.url().endsWith('/api/search') && r.request().method() === 'POST') {
      let body = {};
      try { body = await r.json(); } catch (e) { /* not json */ }
      log.push({ status: r.status(), xcache: r.headers()['x-cache'] || null, cache: body.cache || null,
        query: body.query, answer: (body.answer || body.detail || '').slice(0, 120) });
    }
  });
  await page.goto(base + '/login');
  await page.fill('#email', email);
  await page.fill('#password', password);
  await page.click('button[type=submit]');
  await page.waitForURL((u) => !u.pathname.startsWith('/login'), { timeout: 15000 });
  await page.goto(base + '/documents');
  await page.fill('#doc-title', 'Meera Raghavan v Coastline Builders');
  await page.setInputFiles('#doc-file', pdf);
  await page.click('button[type=submit]');
  await page.getByText('ready', { exact: false }).first().waitFor({ timeout: 60000 });
  for (let i = 0; i < 60; i++) {  // wait until no document is pending or processing
    const txt = await page.textContent('body');
    if (!/pending|processing/i.test(txt)) break;
    await page.waitForTimeout(1000);
  }
  await shot('01-documents-ready');

  const ask = async (q, name) => {
    await page.goto(base + '/search');
    const box = page.locator('textarea, input[type=text]').first();
    await box.fill(q);
    const t0 = Date.now();
    const [resp] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith('/api/search') && r.request().method() === 'POST', { timeout: 60000 }),
      page.click('button[type=submit]'),
    ]);
    const ms = Date.now() - t0;  // click to response received (render wait not included)
    await page.waitForTimeout(400);
    log[log.length - 1 >= 0 ? log.length - 1 : 0].browser_ms = ms;
    await shot(name);
    return resp.status();
  };
  const Q = 'What rate of compensation did the commission award for the delay in possession?';
  await ask(Q, '02-first-question-miss');
  await ask(Q, '03-same-question-hit');
  await ask('What compensation rate did the commission award for the delay in possession?', '04-reworded-semantic-hit');
  await ask('Is the builder liable for the delay in possession?', '05-liable-miss');
  await ask('Is the builder not liable for the delay in possession?', '06-not-liable-WRONG-semantic-hit');
  execSync(`kill -STOP ${redisPid}`);
  try {
    await ask(Q, '07-redis-frozen-still-answers');
    await page.goto(base + '/documents');
    await page.waitForTimeout(1500);
    await shot('08-redis-frozen-documents-page');
  } finally {
    execSync(`kill -CONT ${redisPid}`);
  }
  fs.writeFileSync(path.join(out, 'browser-searches.json'), JSON.stringify(log, null, 2) + '\n');
  console.log(JSON.stringify(log, null, 1));
  await browser.close();
})().catch((e) => { try { execSync(`kill -CONT ${redisPid}`); } catch (_) { /* */ } console.error(e); process.exit(1); });
