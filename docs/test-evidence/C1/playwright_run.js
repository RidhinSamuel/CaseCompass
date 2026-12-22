const { chromium } = require('playwright');
const { execSync } = require('child_process');
const OUT = '/home/user/CaseCompass/.claude/worktrees/agent-adf7e681ad0b04f85/docs/test-evidence/C1';
const SP = '/tmp/claude-0/s/060320095342/scratchpad/pw';
const BASE = 'http://localhost:5199';
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok, extra }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
  const page = await ctx.newPage();
  const shot = (n) => page.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70, fullPage: true });
  const email = `c1-${Date.now()}@example.com`;
  await page.goto(`${BASE}/register`);
  await page.getByLabel('Full Name').fill('C1 Tester');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill('correct-horse-battery');
  await page.getByRole('button', { name: /create|register|sign up/i }).click();
  await page.waitForURL(/dashboard|documents|\/$/, { timeout: 15000 }).catch(() => {});
  await page.goto(`${BASE}/documents`);
  await page.getByLabel(/Document Title/).waitFor();

  // 1. tag input: Enter, comma, remove, over-long error
  const tags = page.getByLabel('Tags (optional)');
  await tags.fill('Lease'); await tags.press('Enter');
  await tags.type('Roof Repair,'); await tags.type('temp'); await tags.press('Enter');
  await page.getByRole('button', { name: 'Remove tag temp' }).click();
  const chips = await page.getByRole('list', { name: 'Selected tags' }).locator('li').allInnerTexts();
  check('tag chips lower-case, comma and Enter add, x removes', JSON.stringify(chips.map(s=>s.trim())) === JSON.stringify(['lease', 'roof repair']), JSON.stringify(chips));
  await tags.fill('x'.repeat(41)); await tags.press('Enter');
  const alert = await page.getByRole('alert').filter({ hasText: 'at most 40' }).count();
  check('over-long tag shows an alert', alert === 1);
  await shot('01-documents-tag-input');
  await tags.fill('');

  // 2. paste text with tags and a case
  await page.getByLabel(/Document Title/).fill('Lease dispute note');
  await page.getByLabel(/Case ID/).fill('C1-DEMO');
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Case Text Content/).fill('The tenant withheld rent because the landlord did not repair the roof. Liquidated damages of 500 dollars per day were claimed.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();
  check('chips cleared after submit', (await page.getByRole('list', { name: 'Selected tags' }).count()) === 0);

  // 3. PDF upload with tags
  await page.getByRole('button', { name: 'Upload PDF' }).click();
  await page.getByLabel(/Document Title/).fill('Appeal judgment');
  await page.getByLabel(/Case ID/).fill('C1-DEMO');
  await page.getByLabel(/PDF File/).setInputFiles(`${SP}/appeal.pdf`);
  await page.getByLabel('Tags (optional)').fill('Appeal'); await page.getByLabel('Tags (optional)').press('Enter');
  await page.getByLabel('Tags (optional)').type('Roof'); // left unfinished: added on blur
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();

  // 4. one document without tags (paste)
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel(/Document Title/).fill('Untagged memo');
  await page.getByLabel(/Case ID/).fill('C1-DEMO');
  await page.getByLabel(/Case Text Content/).fill('A memo about force majeure and the pandemic lockdown delaying construction.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await page.getByText(/Document uploaded/).waitFor();

  // run the ingest worker code on the pending documents (no RabbitMQ here)
  execSync(`cd /home/user/CaseCompass/.claude/worktrees/agent-adf7e681ad0b04f85/backend && uv run python ${SP}/ingest_all.py`, { stdio: 'inherit', env: process.env });
  await page.reload();
  await page.getByText('Appeal judgment').waitFor();
  await page.getByText('ready').first().waitFor();
  const badges = await page.getByTestId('source-badge').allInnerTexts();
  check('documents show source badges (PDF upload x1, Pasted text x2)', badges.filter(b=>b==='PDF upload').length===1 && badges.filter(b=>b==='Pasted text').length===2, JSON.stringify(badges));
  const lists = await page.getByRole('list', { name: 'Tags' }).allInnerTexts();
  check('documents show their tags (untagged shows none)', lists.length === 2, JSON.stringify(lists));
  await shot('02-documents-list-badges-tags');

  // 5. case detail
  await page.goto(`${BASE}/cases/C1-DEMO`);
  await page.getByText('Appeal judgment').waitFor();
  check('case detail has badges', (await page.getByTestId('source-badge').count()) === 3);
  check('case upload form has the tag input', (await page.getByLabel('Tags (optional)').count()) === 1);
  await shot('03-case-detail-badges-tags');
  await page.getByLabel('Question').fill('Who must repair the roof?');
  await page.getByRole('button', { name: 'Search case' }).click();
  await page.getByTestId('case-search-result').waitFor();
  check('case search hits show badges', (await page.getByTestId('case-search-result').getByTestId('source-badge').count()) >= 1);
  await shot('04-case-search-hits');

  // 6. API filters through the logged-in browser session
  const post = async (data) => (await page.request.post(`${BASE}/api/search`, { headers: { Origin: BASE }, data })).json();
  const all = await post({ query: 'repair the roof', top_k: 10 });
  const titles = (r) => [...new Set(r.hits.map(h => h.document_title))].sort();
  const lease = await post({ query: 'repair the roof', top_k: 10, tags: ['LEASE'] });
  const appeal = await post({ query: 'repair the roof', top_k: 10, tags: ['appeal', 'nothing'] });
  const none = await post({ query: 'repair the roof', top_k: 10, tags: ['nothing'] });
  const up = await post({ query: 'repair the roof', top_k: 10, source: 'upload' });
  check('search without filter sees all 3 documents', titles(all).length === 3, JSON.stringify(titles(all)));
  check('tag filter lease -> only the pasted lease note', JSON.stringify(titles(lease)) === JSON.stringify(['Lease dispute note']), JSON.stringify(titles(lease)));
  check('tag filter any-of appeal|nothing -> only the PDF', JSON.stringify(titles(appeal)) === JSON.stringify(['Appeal judgment']), JSON.stringify(titles(appeal)));
  check('unknown tag -> no hits', none.hits.length === 0);
  check('source=upload -> only the PDF', JSON.stringify(titles(up)) === JSON.stringify(['Appeal judgment']), JSON.stringify(titles(up)));
  check('hits expose source and tags', all.hits.every(h => ['upload','paste'].includes(h.source) && Array.isArray(h.tags)));
  const bad = await page.request.post(`${BASE}/api/search`, { headers: { Origin: BASE }, data: { query: 'x', source: 'email' } });
  check('invalid source is 422', bad.status() === 422);

  // 7. Search page and light theme
  await page.goto(`${BASE}/search`);
  await page.getByRole('textbox').first().fill('repair the roof');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await page.getByText(/Relevance/).first().waitFor();
  await shot('05-search-page-hits');
  const ctx2 = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'light', storageState: await ctx.storageState() });
  const p2 = await ctx2.newPage();
  await p2.goto(`${BASE}/documents`);
  await p2.getByText('Appeal judgment').waitFor();
  await p2.screenshot({ path: `${OUT}/06-documents-light.jpg`, type: 'jpeg', quality: 70, fullPage: true });
  const ctx3 = await browser.newContext({ viewport: { width: 390, height: 800 }, storageState: await ctx.storageState() });
  const p3 = await ctx3.newPage();
  await p3.goto(`${BASE}/documents`);
  await p3.getByText('Appeal judgment').waitFor();
  check('no horizontal scroll at 390 px', await p3.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await p3.screenshot({ path: `${OUT}/07-documents-mobile.jpg`, type: 'jpeg', quality: 70, fullPage: true });
  require('fs').writeFileSync(`${SP}/results.json`, JSON.stringify(results, null, 1));
  console.log(`${results.filter(r=>r.ok).length}/${results.length} checks passed`);
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
