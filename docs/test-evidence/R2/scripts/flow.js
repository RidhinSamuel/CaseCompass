const { chromium } = require('playwright');
const BASE = 'http://localhost:5452', OUT = '/home/user/wt-retestR2/docs/test-evidence/R2';
const shot = (page, name) => page.screenshot({ path: `${OUT}/${name}.jpg`, type: 'jpeg', quality: 70 });
(async () => {
  const b = await chromium.launch({ args: ['--no-sandbox'] });
  const ctx = await b.newContext({ viewport: { width: 1280, height: 800 } }); const page = await ctx.newPage();
  const email = `flow${Date.now()}@example.com`;
  await page.goto(BASE + '/register'); await page.fill('#full-name', 'Flow User'); await page.fill('#email', email); await page.fill('#password', 'Passw0rd!long1');
  await page.getByRole('button', { name: 'Create Account' }).click(); await page.waitForURL(/dashboard/); await shot(page, 'flow-01-registered-dashboard');
  await page.getByRole('button', { name: 'Log out' }).click(); await page.waitForURL(/login/);
  await page.fill('#email', email); await page.fill('#password', 'Passw0rd!long1'); await page.getByRole('button', { name: /^(log in|login|sign in)/i }).click(); await page.waitForURL(/dashboard/);
  await page.goto(BASE + '/documents');
  await page.fill('#doc-title', 'Pasted interest note'); await page.fill('#doc-case', 'FLOW-1');
  await page.getByRole('button', { name: 'Paste text' }).click(); await page.fill('#doc-text', 'The lessee shall pay interest at 18% per annum on arrears. The security deposit is Rs 45,000. Notice of 30 days is required.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click(); await page.waitForTimeout(1000);
  await page.fill('#doc-title', 'Sample judgment PDF'); await page.fill('#doc-case', 'FLOW-1');
  await page.getByRole('button', { name: 'Upload PDF' }).click(); await page.setInputFiles('#doc-file', '/home/user/wt-retestR2/samples/Meera_Raghavan_v_Coastline_Builders.pdf');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  for (let i = 0; i < 40; i++) { await page.waitForTimeout(3000); const t = await page.locator('main').innerText(); if ((t.match(/ready/gi) || []).length >= 2 && !/pending|processing/i.test(t)) break; }
  await shot(page, 'flow-02-documents-ready');
  console.log('status words:', (await page.locator('main').innerText()).match(/ready|pending|processing|failed/gi));
  await page.goto(BASE + '/search'); await page.fill('textarea, input[type=text], input:not([type])', 'What interest applies to arrears? ' + Math.random());
  await page.getByRole('button', { name: /search|ask/i }).first().click(); await page.waitForSelector('text=/Match 1 of/i', { timeout: 40000 });
  console.log('answer:', (await page.locator('main').innerText()).split('\n').filter(l => /18%|could not/i.test(l)).slice(0, 2));
  await shot(page, 'flow-03-search-result');
  await b.close();
})();
