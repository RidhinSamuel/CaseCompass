// R4 browser click-through (Chromium, Vite dev server on :5173 proxying to a real API): register, log in, paste
// whitespace / zero-width / control-character text (T-R3-3, T-R4-1), paste normal text, upload a 100-page PDF,
// then the Search page case filter at 320 px with long ids that differ in the middle (T-R3-4, T-R4-4).
//   NODE_PATH=/opt/node-tools/node_modules PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node pw_ui.js OUTDIR PDF
const { chromium } = require('playwright');
const OUT = process.argv[2], PDF = process.argv[3], B = 'http://localhost:5173';
const mk = (n) => `Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Order-${n}-Bench-Final-Hearing-Notes`;
const ids = [mk('1'), mk('2'), mk('av'), mk('dv')];
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 900 } });
  const page = await ctx.newPage();
  const email = `r4ui${Date.now()}@example.com`, pw = 'Sup3r-secret-pass!';
  await page.goto(B + '/register');
  await page.fill('#full-name', 'R4 Tester'); await page.fill('#email', email); await page.fill('#password', pw);
  await page.click('button[type=submit]'); await page.waitForTimeout(2500);
  if (page.url().includes('login')) { await page.fill('#email', email); await page.fill('#password', pw); await page.click('button[type=submit]'); await page.waitForTimeout(2000); }
  console.log('signed in at', page.url());
  await page.goto(B + '/documents'); await page.waitForSelector('#doc-title');
  await page.click('text=Paste text');
  const res = {};
  const cases = [['zero-width', '\u200b\u200b\u200d\ufeff'], ['soft-hyphen', '\u00ad\u00ad'], ['control-chars', '\u0001\u0002\u0003'], ['normal', 'The court held that interest is payable at nine percent.']];
  for (const [name, txt] of cases) {
    await page.fill('#doc-title', 'R4 ' + name); await page.fill('#doc-text', txt);
    await page.click('button[type=submit]'); await page.waitForTimeout(1500);
    const alert = await page.$$eval('[role=alert]', (es) => es.map((e) => e.textContent.trim().slice(0, 140)));
    res[name] = alert; console.log(name, JSON.stringify(alert));
    if (name === 'zero-width') await page.screenshot({ path: OUT + '/T-R3-3-ui-zero-width-paste-rejected.jpg', type: 'jpeg', quality: 70 });
    if (name === 'control-chars') await page.screenshot({ path: OUT + '/T-R4-1-ui-control-chars-paste-accepted.jpg', type: 'jpeg', quality: 70 });
  }
  await page.click('text=Upload PDF');
  await page.fill('#doc-title', 'R4 honest pdf'); await page.setInputFiles('#doc-file', PDF);
  await page.click('button[type=submit]'); await page.waitForTimeout(7000);
  console.log('pdf alerts', JSON.stringify(await page.$$eval('[role=alert]', (es) => es.map((e) => e.textContent.trim().slice(0, 140)))));
  console.log('titles', JSON.stringify(await page.$$eval('h3, h4', (es) => es.map((e) => e.textContent.trim()).filter((t) => t.startsWith('R4')))));
  await page.screenshot({ path: OUT + '/D8-ui-pdf-upload-100-pages.jpg', type: 'jpeg', quality: 70 });
  for (const [i, id] of ids.entries()) {
    const r = await page.request.post(B + '/api/documents', { headers: { Origin: B }, data: { title: 'case doc ' + i, case_id: id, raw_text: 'Some text of the case ' + id } });
    console.log('create', r.status());
  }
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto(B + '/search'); await page.waitForSelector('#case-filter'); await page.waitForTimeout(1200);
  const opts = await page.$$eval('#case-filter option', (os) => os.map((o) => ({ label: o.textContent, value: o.value, title: o.title })));
  console.log(JSON.stringify(opts, null, 1));
  const labels = opts.filter((o) => o.value).map((o) => o.label);
  console.log('labels', labels.length, 'distinct', new Set(labels).size);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  console.log('horizontal overflow px at 320:', overflow);
  await page.screenshot({ path: OUT + '/T-R3-4-search-320-case-filter.jpg', type: 'jpeg', quality: 70 });
  await browser.close();
})();
