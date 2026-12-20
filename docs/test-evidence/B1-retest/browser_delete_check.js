// B1 retest: physical browser check (Playwright Chromium, trace off) against the real stack:
// Vite dev server -> uvicorn --workers 2 -> Postgres + Redis, real ingest worker, real MiniLM,
// quote_llm.py (the answer quotes passage [1]). Upload the sample PDF and paste a note with a
// marked sentence, ask the same question twice (miss, hit), delete the note, ask again: the
// marked sentence must not be on the page (answer or sources).
// Usage: node browser_delete_check.js FRONTEND_URL EMAIL PASSWORD OUT_DIR
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const [base, email, password, out] = process.argv.slice(2);
const pdf = path.resolve(__dirname, '../../../samples/Meera_Raghavan_v_Coastline_Builders.pdf');
const MARK = 'ZEBRA-41';
const NOTE = `Clause ${MARK}: the builder shall pay compensation at nine percent per annum for every month of delay in handing over possession of the flat.`;
const Q = 'What compensation must the builder pay for each month of delay in handing over possession?';
const log = [];

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.on('dialog', (d) => d.accept());
  const shot = (name) => page.screenshot({ path: path.join(out, name + '.jpg'), type: 'jpeg', quality: 70 });
  page.on('response', async (r) => {
    if (r.url().endsWith('/api/search') && r.request().method() === 'POST') {
      let body = {};
      try { body = await r.json(); } catch (e) { /* not json */ }
      log.push({ status: r.status(), xcache: r.headers()['x-cache'] || null, cache: body.cache || null,
        answer: (body.answer || '').slice(0, 160), sources_with_mark: (body.hits || []).filter((h) => h.content.includes(MARK)).length });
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
  await page.click('form button[type=submit]');
  await page.waitForTimeout(1500);
  await page.fill('#doc-title', 'Marked note');
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.fill('#doc-text', NOTE);
  await page.click('form button[type=submit]');
  for (let i = 0; i < 90; i++) {
    const txt = await page.textContent('body');
    if (/Marked note/.test(txt) && /Meera Raghavan/.test(txt) && !/pending|processing/i.test(txt)) break;
    await page.waitForTimeout(1000);
    if (i % 5 === 4) await page.reload();
  }
  await shot('01-documents-ready');

  const ask = async (name) => {
    await page.goto(base + '/search');
    await page.locator('input[type=text]').first().fill(Q);
    await Promise.all([
      page.waitForResponse((r) => r.url().endsWith('/api/search') && r.request().method() === 'POST', { timeout: 60000 }),
      page.click('button[type=submit]'),
    ]);
    await page.waitForTimeout(600);
    await shot(name);
    const onPage = (await page.textContent('body')).includes(MARK);
    log[log.length - 1].mark_on_page = onPage;
    return onPage;
  };
  const first = await ask('02-first-question-miss');
  const second = await ask('03-same-question-hit');

  await page.goto(base + '/documents');
  await page.getByRole('button', { name: 'Delete Marked note' }).click();
  for (let i = 0; i < 20 && (await page.textContent('body')).includes('Marked note'); i++) await page.waitForTimeout(500);
  await shot('04-note-deleted');

  const third = await ask('05-after-delete-text-gone');
  const fourth = await ask('06-after-delete-repeat');
  await browser.close();
  const result = { log, before_delete_mark_shown: [first, second], after_delete_mark_shown: [third, fourth],
    verdict: !third && !fourth && first && second ? 'PASS: deleted text never shown after the delete' : 'FAIL' };
  fs.writeFileSync(path.join(out, 'browser-delete-check.json'), JSON.stringify(result, null, 1));
  console.log(JSON.stringify(result, null, 1));
})();
