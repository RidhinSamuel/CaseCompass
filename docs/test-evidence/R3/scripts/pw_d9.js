const { chromium } = require('playwright');
const OUT = '/home/user/wt-retestR3/docs/test-evidence/R3/';
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 800 }, ignoreHTTPSErrors: true });
  const page = await ctx.newPage();
  const email = `r3d9${Date.now()}@example.com`;
  await page.goto('https://localhost/register');
  await page.fill('#full-name', 'R3 Tester'); await page.fill('#email', email); await page.fill('#password', 'Sup3r-secret-pass!');
  await page.click('button[type=submit]'); await page.waitForTimeout(2500);
  if (page.url().includes('login')) { await page.fill('#email', email); await page.fill('#password', 'Sup3r-secret-pass!'); await page.click('button[type=submit]'); await page.waitForTimeout(2000); }
  console.log('signed in at', page.url());
  await page.goto('https://localhost/documents'); await page.waitForSelector('#doc-title');
  await page.click('text=Paste text');
  await page.fill('#doc-title', 'R3 judgment'); await page.fill('#doc-case', 'R3-CASE');
  await page.fill('#doc-text', 'The court held that the builder is liable to pay compensation at nine percent per annum for delay in handing over possession. The force majeure clause covers only six months of the delay.');
  await page.click('button[type=submit]');
  let status = '';
  for (let i = 0; i < 40; i++) { await page.waitForTimeout(1500); const t = await page.textContent('body'); if (/ready/i.test(t)) { status = 'ready'; break; } }
  console.log('document status seen:', status);
  await page.screenshot({ path: OUT + 'D9-https-document-ready-after-restart.jpg', type: 'jpeg', quality: 70 });
  await page.goto('https://localhost/search');
  await page.fill('textarea, input[type=text], input[type=search]', 'What interest rate applies to the delay?');
  await page.click('button[type=submit]'); await page.waitForTimeout(6000);
  const body = await page.textContent('body'); console.log('search page mentions nine percent:', /nine percent|9/.test(body));
  await page.screenshot({ path: OUT + 'D9-https-search-result.jpg', type: 'jpeg', quality: 70 });
  const cookies = await ctx.cookies(); console.log('cookies', JSON.stringify(cookies.map(c => ({ n: c.name, secure: c.secure, httpOnly: c.httpOnly }))));
  await browser.close();
})();
