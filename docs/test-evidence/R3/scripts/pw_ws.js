const { chromium } = require('playwright');
const OUT = '/home/user/wt-retestR3/docs/test-evidence/R3/';
const B = 'http://localhost:5173';
const PDF = '/tmp/r3run/honest100.pdf';
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 900 } });
  const page = await ctx.newPage();
  const email = `r3ws${Date.now()}@example.com`;
  await page.goto(B + '/register');
  await page.fill('#full-name', 'R3 Tester'); await page.fill('#email', email); await page.fill('#password', 'Sup3r-secret-pass!');
  await page.click('button[type=submit]'); await page.waitForTimeout(2500);
  if (page.url().includes('login')) { await page.fill('#email', email); await page.fill('#password', 'Sup3r-secret-pass!'); await page.click('button[type=submit]'); await page.waitForTimeout(2000); }
  console.log('signed in at', page.url());
  await page.goto(B + '/documents'); await page.waitForSelector('#doc-title');
  await page.click('text=Paste text');
  const results = {};
  for (const [name, txt] of [['whitespace', '   \n\t  '], ['nbsp-emsp', '\u00a0\u2003\u3000'], ['zero-width', '\u200b\u200b'], ['normal', 'The court held that interest is payable at nine percent.']]) {
    await page.fill('#doc-title', 'R3 ' + name); await page.fill('#doc-text', txt);
    await page.click('button[type=submit]'); await page.waitForTimeout(1500);
    const alert = await page.$$eval('[role=alert]', es => es.map(e => e.textContent.trim().slice(0, 140)));
    results[name] = alert;
    console.log(name, JSON.stringify(alert));
    if (name === 'whitespace') await page.screenshot({ path: OUT + 'T-U1-6-ui-whitespace-paste-rejected.jpg', type: 'jpeg', quality: 70 });
  }
  // PDF upload (100 pages) through the real UI
  await page.click('text=Upload PDF');
  await page.fill('#doc-title', 'R3 honest pdf'); await page.setInputFiles('#doc-file', PDF);
  await page.click('button[type=submit]'); await page.waitForTimeout(6000);
  console.log('pdf alerts', JSON.stringify(await page.$$eval('[role=alert]', es => es.map(e => e.textContent.trim().slice(0, 140)))));
  const rows = await page.$$eval('h3, h4', es => es.map(e => e.textContent.trim()).filter(t => t.startsWith('R3')));
  console.log('document titles listed', JSON.stringify(rows));
  await page.screenshot({ path: OUT + 'D8-ui-pdf-upload-after-rollback.jpg', type: 'jpeg', quality: 70 });
  await browser.close();
})();
