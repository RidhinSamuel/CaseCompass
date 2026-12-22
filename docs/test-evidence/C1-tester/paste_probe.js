// Probe: pasting a comma-separated list into the tag field (T-C1-1).
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox'] });
  const p = await (await b.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1 })).newPage();
  const email = `paste-${Date.now()}@example.com`;
  await p.goto(`${process.env.BASE}/register`);
  await p.getByLabel('Full Name').fill('p'); await p.getByLabel('Email Address').fill(email); await p.getByLabel('Password').fill('correct-horse-battery');
  await p.getByRole('button', { name: /create|register|sign up/i }).click();
  await p.waitForURL(/dashboard|documents|\/$/).catch(() => {});
  await p.goto(`${process.env.BASE}/documents`);
  const t = p.getByLabel('Tags (optional)');
  await t.fill('lease, appeal, roof'); await t.press('Enter');
  console.log(JSON.stringify(await p.getByRole('list', { name: 'Selected tags' }).locator('li').allInnerTexts()));
  await p.screenshot({ path: `${process.env.OUT}/10-paste-comma-list-one-tag.jpg`, type: 'jpeg', quality: 70 });
  await b.close();
})();
