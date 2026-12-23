const { chromium } = require('playwright');
const OUT = '/home/user/wt-retestR3/docs/test-evidence/R3/';
const B = 'http://localhost:5173';
const ids = [
 'Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Bench-A',
 'Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Bench-B',
 'Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Order-1-Bench-Final-Hearing-Notes',
 'Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Order-2-Bench-Final-Hearing-Notes',
];
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 320, height: 700 } });
  const page = await ctx.newPage();
  const email = `r3${Date.now()}@example.com`;
  await page.goto(B + '/register');
  await page.fill('#full-name', 'R3 Tester'); await page.fill('#email', email); await page.fill('#password', 'Sup3r-secret-pass!');
  await page.click('button[type=submit]');
  await page.waitForURL(/login|dashboard|\/$/, { timeout: 15000 }).catch(()=>{});
  if (page.url().includes('login')) { await page.fill('#email', email); await page.fill('#password', 'Sup3r-secret-pass!'); await page.click('button[type=submit]'); await page.waitForTimeout(1500); }
  console.log('after login url', page.url());
  for (const id of ids) {
    const r = await page.request.post(B + '/api/documents', { data: { title: 'doc ' + id.slice(-8), case_id: id, raw_text: 'Some text of the case ' + id } });
    console.log('create', r.status());
  }
  await page.goto(B + '/search'); await page.waitForSelector('#case-filter');
  await page.waitForTimeout(1000);
  const opts = await page.$$eval('#case-filter option', os => os.map(o => ({ label: o.textContent, value: o.value, title: o.title })));
  console.log(JSON.stringify(opts, null, 1));
  const labels = opts.filter(o => o.value).map(o => o.label);
  const dup = labels.filter((l, i) => labels.indexOf(l) !== i);
  console.log('duplicate labels:', JSON.stringify(dup));
  const ov = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  console.log('overflow', JSON.stringify(ov));
  await page.screenshot({ path: OUT + 'T-R2-5-search-320-case-filter.jpg', type: 'jpeg', quality: 70 });
  await browser.close();
})();
