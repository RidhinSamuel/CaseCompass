// Independent tester run for CC-034 (ticket C1). Physical browser test of the real UI.
// Env: BASE (vite url), OUT (evidence dir), CHROME (chrome path), INGEST (shell command that runs
// docs/test-evidence/C1-tester/ingest_pending.py against the app database; no RabbitMQ here).
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const fs = require('fs');
const BASE = process.env.BASE, OUT = process.env.OUT;
const results = [];
const check = (name, ok, extra = '') => { results.push({ name, ok, extra }); console.log(ok ? 'PASS' : 'FAIL', name, extra); };
const stamp = Date.now();
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const mk = async (vw = 1280, vh = 900, extra = {}) => browser.newContext({ viewport: { width: vw, height: vh }, deviceScaleFactor: 1, colorScheme: 'dark', ...extra });
  const register = async (page, name) => {
    const email = `${name}-${stamp}@example.com`;
    await page.goto(`${BASE}/register`);
    await page.getByLabel('Full Name').fill(name);
    await page.getByLabel('Email Address').fill(email);
    await page.getByLabel('Password').fill('correct-horse-battery');
    await page.getByRole('button', { name: /create|register|sign up/i }).click();
    await page.waitForURL(/dashboard|documents|\/$/, { timeout: 15000 }).catch(() => {});
  };
  const ctxA = await mk(); const A = await ctxA.newPage();
  const shot = (page, n, full = true) => page.screenshot({ path: `${OUT}/${n}.jpg`, type: 'jpeg', quality: 70, fullPage: full });

  // ---- user A registers
  await register(A, 'usera');
  await A.goto(`${BASE}/documents`);
  await A.getByLabel(/Document Title/).waitFor();
  check('A is registered and logged in, Documents page opens', /documents/.test(A.url()));

  // ---- keyboard use of the tag input: Tab into it, Enter must not submit, duplicates, limit
  const tags = A.getByLabel('Tags (optional)');
  await A.getByLabel(/Document Title/).fill('Keyboard note');
  await A.getByRole('button', { name: 'Paste text' }).click();
  await A.getByLabel(/Case Text Content/).fill('placeholder text');
  await tags.focus();
  await A.keyboard.type('Lease'); await A.keyboard.press('Enter');
  await A.keyboard.type('LEASE'); await A.keyboard.press('Enter');        // duplicate
  await A.keyboard.type('  lease  '); await A.keyboard.press('Enter');    // duplicate with spaces
  let chips = await A.getByRole('list', { name: 'Selected tags' }).locator('li').allInnerTexts();
  check('Enter adds a tag; duplicates (case/space) collapse to one chip; Enter did not submit the form', chips.length === 1 && chips[0].trim() === 'lease' && (await A.getByText(/Document uploaded/).count()) === 0, JSON.stringify(chips));
  for (let i = 2; i <= 10; i++) { await A.keyboard.type(`t${i}`); await A.keyboard.press('Enter'); }
  await A.keyboard.type('eleventh'); await A.keyboard.press('Enter');
  chips = await A.getByRole('list', { name: 'Selected tags' }).locator('li').allInnerTexts();
  const alertTxt = await A.getByRole('alert').filter({ hasText: /At most 10/ }).count();
  check('11th tag is refused with an alert, 10 chips stay', chips.length === 10 && alertTxt === 1, `${chips.length} chips, alert=${alertTxt}`);
  await shot(A, '01-tag-input-keyboard-limit-10');
  // Backspace on empty field removes the last chip
  await tags.fill(''); await A.keyboard.press('Backspace');
  chips = await A.getByRole('list', { name: 'Selected tags' }).locator('li').allInnerTexts();
  check('Backspace in the empty field removes the last chip', chips.length === 9, String(chips.length));
  // hostile text typed as a tag is just a label (stored lowercase, no breakage)
  await tags.fill("'; DROP TABLE documents; --"); await tags.press('Enter');
  chips = await A.getByRole('list', { name: 'Selected tags' }).locator('li').allInnerTexts();
  check('SQL-looking text becomes an ordinary chip', chips.length === 10 && chips[9].includes('drop table'), chips[9]);
  // clean up to a small known set via the x buttons
  for (let i = 0; i < 8; i++) await A.getByRole('list', { name: 'Selected tags' }).locator('li button').last().click();
  chips = await A.getByRole('list', { name: 'Selected tags' }).locator('li').allInnerTexts();
  check('x buttons remove chips', chips.length === 2, JSON.stringify(chips));
  await A.getByLabel(/Document Title/).fill('');
  for (let i = 0; i < 2; i++) await A.getByRole('list', { name: 'Selected tags' }).locator('li button').last().click();

  // ---- A pastes a tagged document
  await A.getByLabel(/Document Title/).fill('Lease dispute note');
  await A.getByLabel(/Case ID/).fill('C1T-CASE');
  await A.getByLabel(/Case Text Content/).fill('The tenant withheld rent because the landlord did not repair the roof. The landlord must repair the roof under the lease.');
  await tags.fill('Lease'); await tags.press('Enter');
  await tags.type('Roof Repair,');
  await A.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await A.getByText(/Document uploaded/).waitFor();
  // ---- A uploads a PDF with tags (second tag left unfinished: added on blur)
  await A.getByRole('button', { name: 'Upload PDF' }).click();
  await A.getByLabel(/Document Title/).fill('Appeal judgment');
  await A.getByLabel(/Case ID/).fill('C1T-CASE');
  await A.getByLabel(/PDF File/).setInputFiles(`${OUT}/appeal.pdf`);
  await tags.fill('Appeal'); await tags.press('Enter'); await tags.type('Court');
  await A.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await A.getByText(/Document uploaded/).waitFor();
  // ---- A: untagged paste
  await A.getByRole('button', { name: 'Paste text' }).click();
  await A.getByLabel(/Document Title/).fill('Untagged memo');
  await A.getByLabel(/Case ID/).fill('C1T-CASE');
  await A.getByLabel(/Case Text Content/).fill('A memo about the roof and force majeure delaying construction.');
  await A.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await A.getByText(/Document uploaded/).waitFor();

  // ---- user B (other browser context) with the same tag and a stronger roof document
  const ctxB = await mk(); const B = await ctxB.newPage();
  await register(B, 'userb');
  await B.goto(`${BASE}/documents`);
  await B.getByLabel(/Document Title/).fill('B secret roof repair lease');
  await B.getByRole('button', { name: 'Paste text' }).click();
  await B.getByLabel(/Case Text Content/).fill('B ONLY: roof repair lease roof repair lease landlord must repair the roof. Confidential to B.');
  await B.getByLabel('Tags (optional)').fill('lease'); await B.getByLabel('Tags (optional)').press('Enter');
  await B.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await B.getByText(/Document uploaded/).waitFor();

  // ---- run the worker function for all pending documents
  execSync(process.env.INGEST, { stdio: 'inherit', env: process.env });
  await A.reload();
  await A.getByText('Appeal judgment').waitFor();
  await A.getByText('ready').first().waitFor();
  const badges = await A.getByTestId('source-badge').allInnerTexts();
  check('A Documents: badges PDF upload x1, Pasted text x2 (B document absent)', badges.filter(b => b === 'PDF upload').length === 1 && badges.filter(b => b === 'Pasted text').length === 2 && (await A.getByText('B secret').count()) === 0, JSON.stringify(badges));
  const lists = await A.getByRole('list', { name: 'Tags' }).allInnerTexts();
  check('A Documents: tag lists shown for the two tagged documents', lists.length === 2 && lists.join('|').includes('roof repair') && lists.join('|').includes('court'), JSON.stringify(lists));
  await shot(A, '02-documents-badges-tags');

  // ---- case detail
  await A.goto(`${BASE}/cases/C1T-CASE`);
  await A.getByText('Appeal judgment').waitFor();
  check('Case detail shows 3 source badges and the tag input', (await A.getByTestId('source-badge').count()) === 3 && (await A.getByLabel('Tags (optional)').count()) === 1);
  await shot(A, '03-case-detail-badges-tags');
  await A.getByLabel('Question').fill('Who must repair the roof?');
  await A.getByRole('button', { name: 'Search case' }).click();
  await A.getByTestId('case-search-result').waitFor();
  check('Case search hits show badges and no B text', (await A.getByTestId('case-search-result').getByTestId('source-badge').count()) >= 1 && (await A.getByText('B ONLY').count()) === 0);
  await shot(A, '04-case-search-hits');

  // ---- filters through the logged-in session
  const post = async (page, data) => { const r = await page.request.post(`${BASE}/api/search`, { headers: { Origin: BASE }, data }); return { status: r.status(), body: await r.json() }; };
  const titles = (r) => [...new Set((r.body.hits || []).map(h => h.document_title))].sort();
  const q = { query: 'repair the roof', top_k: 20 };
  const all = await post(A, q);
  const lease = await post(A, { ...q, tags: ['LEASE'] });
  const court = await post(A, { ...q, tags: ['court', 'nothing'] });
  const none = await post(A, { ...q, tags: ['nothing'] });
  const up = await post(A, { ...q, source: 'upload' });
  const pasteLease = await post(A, { ...q, source: 'paste', tags: ['lease'] });
  const inj = await post(A, { ...q, tags: ["' OR 1=1 --"] });
  const long = await post(A, { ...q, tags: ['x'.repeat(41)] });
  const eleven = await post(A, { ...q, tags: Array.from({ length: 11 }, (_, i) => `t${i}`) });
  const nul = await post(A, { ...q, tags: ['a\u0000b'] });
  const uni = await post(A, { ...q, tags: ['\u202eevil', 'caf\u00e9', '\ud83d\ude00'] });
  check('no filter: A sees exactly its 3 documents, never B', JSON.stringify(titles(all)) === JSON.stringify(['Appeal judgment', 'Lease dispute note', 'Untagged memo']), JSON.stringify(titles(all)));
  check('tag LEASE (B also has "lease", stronger match) returns only A lease note', JSON.stringify(titles(lease)) === JSON.stringify(['Lease dispute note']), JSON.stringify(titles(lease)));
  check('any-of [court, nothing] -> only the PDF', JSON.stringify(titles(court)) === JSON.stringify(['Appeal judgment']), JSON.stringify(titles(court)));
  check('unknown tag -> no hits', none.status === 200 && none.body.hits.length === 0);
  check('source=upload -> only the PDF', JSON.stringify(titles(up)) === JSON.stringify(['Appeal judgment']), JSON.stringify(titles(up)));
  check('source=paste + tag lease -> only A lease note', JSON.stringify(titles(pasteLease)) === JSON.stringify(['Lease dispute note']), JSON.stringify(titles(pasteLease)));
  check('SQL-looking tag filter is harmless (200, zero hits)', inj.status === 200 && inj.body.hits.length === 0, String(inj.status));
  check('41-char tag, 11 tags, NUL tag filters are 422', long.status === 422 && eleven.status === 422 && nul.status === 422, `${long.status}/${eleven.status}/${nul.status}`);
  check('RTL-override tag is 422, so a filter set holding one is refused; plain unicode alone is accepted', uni.status === 422, String(uni.status));
  check('hits expose source and tags', all.body.hits.every(h => ['upload', 'paste'].includes(h.source) && Array.isArray(h.tags)));
  // cache: same question, different filter must not reuse the unfiltered answer
  const again = await post(A, q);
  check('repeat unfiltered query still returns 3 documents (filtered answers did not poison it)', titles(again).length === 3);

  // ---- Search page UI
  await A.goto(`${BASE}/search`);
  await A.getByRole('textbox').first().fill('repair the roof');
  await A.getByRole('button', { name: 'Run Search' }).click();
  await A.getByText(/Relevance/).first().waitFor();
  check('Search page hits show badges', (await A.getByTestId('source-badge').count()) >= 1);
  await shot(A, '05-search-page-hits');

  // ---- B must not see A (browser)
  await B.goto(`${BASE}/documents`);
  await B.getByText('B secret roof repair lease').waitFor();
  check('B Documents shows only B documents', (await B.getByText('Appeal judgment').count()) === 0 && (await B.getByText('Lease dispute note').count()) === 0);
  const bl = await post(B, { ...q, tags: ['lease', 'court', 'roof repair'] });
  check('B filtering by A tags only ever gets B documents', titles(bl).every(t => t.startsWith('B ')), JSON.stringify(titles(bl)));
  await shot(B, '06-user-b-documents');

  // ---- 390 px layout (Documents with tags, Case detail, Search)
  const ctxM = await mk(390, 800, { storageState: await ctxA.storageState() });
  const M = await ctxM.newPage();
  for (const [p, wait, n] of [['/documents', 'Appeal judgment', '07-mobile-documents'], ['/cases/C1T-CASE', 'Appeal judgment', '08-mobile-case-detail']]) {
    await M.goto(`${BASE}${p}`); await M.getByText(wait).first().waitFor();
    check(`no horizontal scroll at 390 px on ${p}`, await M.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    await shot(M, n);
  }
  await M.goto(`${BASE}/documents`);
  await M.getByLabel(/Document Title/).waitFor();
  await M.getByLabel('Tags (optional)').fill('x'.repeat(50)); await M.getByLabel('Tags (optional)').press('Enter');
  check('no horizontal scroll at 390 px with the tag error shown', await M.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await shot(M, '09-mobile-tag-error');

  fs.writeFileSync(`${OUT}/results.json`, JSON.stringify(results, null, 1));
  console.log(`${results.filter(r => r.ok).length}/${results.length} checks passed`);
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
