const { chromium } = require('/opt/node22/lib/node_modules/playwright');
const OUT = '/home/user/wt-testD9/docs/test-evidence/D9-tester';
const PDF = '/home/user/wt-testD9/samples/Meera_Raghavan_v_Coastline_Builders.pdf';
const email = `t9-${Date.now()}@example.com`, pw = 'correct-horse-battery';
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ ignoreHTTPSErrors: true, baseURL: 'https://localhost', viewport: { width: 1200, height: 800 } });
  const page = await ctx.newPage(); page.setDefaultTimeout(60000);
  const logs = [], reqs = [];
  page.on('console', m => { if (['error','warning'].includes(m.type())) logs.push(`[${m.type()}] ${m.text()}`); });
  page.on('request', r => reqs.push(r.url()));
  const shot = async n => { await page.waitForTimeout(1500); await page.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70 }); };
  // 1 plain HTTP entry must end on https
  await page.goto('http://localhost/documents');
  console.log('after http entry url:', page.url());
  await shot('01-http-entry-lands-on-https-login');
  await page.goto('/register');
  await page.getByLabel('Full Name').fill('D9 Tester'); await page.getByLabel('Email Address').fill(email); await page.getByLabel('Password').fill(pw);
  await page.getByRole('button', { name: /create account|register|sign up/i }).click();
  await page.waitForURL(/dashboard/); await shot('02-registered-dashboard');
  const cookies = await ctx.cookies();
  console.log('cookies', JSON.stringify(cookies.map(c => ({n:c.name,secure:c.secure,httpOnly:c.httpOnly,sameSite:c.sameSite,path:c.path}))));
  console.log('document.cookie visible to JS:', JSON.stringify(await page.evaluate(() => document.cookie)));
  // 2 log out and log in through the form
  await page.getByRole('button', { name: 'Log out' }).click(); await page.waitForURL(/login/);
  await page.getByLabel('Email Address').fill(email); await page.getByLabel('Password').fill(pw);
  await page.getByRole('button', { name: /sign in|log in|login/i }).click(); await page.waitForURL(/dashboard/); await shot('03-logged-in-again');
  // 3 paste text
  await page.goto('/documents'); await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel('Document Title *').fill('<img src=x onerror=alert(1)> lease dispute');
  await page.getByLabel('Case ID / Reference (Optional)').fill('D9-1');
  await page.getByLabel('Case Text Content *').fill('The tenant failed to pay rent for six months and the landlord served a notice. The court held that the eviction was valid because the lease allowed termination after three months of arrears.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.locator('.badge', { hasText: /^ready$/ }).first().waitFor({ timeout: 120000 }); await shot('04-pasted-text-ready');
  // 4 PDF upload
  const dialogs = []; page.on('dialog', d => { dialogs.push(d.message()); d.dismiss(); });
  const fi = page.locator('input[type=file]');
  if (await fi.count() === 0) { await page.getByRole('button', { name: /upload/i }).first().click(); }
  await page.getByLabel('Document Title *').fill('Meera v Coastline (PDF)');
  await page.locator('input[type=file]').first().setInputFiles(PDF);
  const ub = page.getByRole('button', { name: /upload|queue/i }); 
  await shot('05-pdf-selected');
  console.log('upload buttons:', await ub.allTextContents());
  await ub.last().click().catch(e => console.log('upload click err', e.message.slice(0,100)));
  await page.getByText('Meera v Coastline (PDF)').waitFor(); await page.locator('.badge', { hasText: /^ready$/ }).nth(1).waitFor({ timeout: 180000 }); await shot('06-after-pdf-upload');
  // 5 search
  await page.goto('/search'); await page.getByPlaceholder(/Ask a legal question/).fill('Was the eviction valid after arrears?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/FAKE-LLM-ANSWER/).waitFor(); await shot('07-search-answer');
  // 6 response headers on SPA and 404 route
  const r = await page.request.get('/nonexistent/route'); console.log('SPA fallback', r.status(), r.headers()['strict-transport-security'], r.headers()['cache-control']);
  // 7 session persistence after reload, then log out and back button
  await page.reload(); console.log('after reload url', page.url());
  await page.getByRole('button', { name: 'Log out' }).click(); await page.waitForURL(/login/);
  await page.goBack(); await page.waitForTimeout(1500); console.log('after back url', page.url()); await shot('08-after-logout-back');
  console.log('non-https requests:', reqs.filter(u => u.startsWith('http:') && !u.startsWith('http://localhost/documents')).slice(0,5));
  console.log('dialogs (alert from title payload?):', dialogs);
  console.log('console problems:', JSON.stringify(logs.slice(0,10)));
  await b.close();
})().catch(e => { console.error('FAIL', e); process.exit(1); });
