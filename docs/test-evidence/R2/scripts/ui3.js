const { chromium } = require('playwright');
const { execSync, spawn } = require('child_process');
const BASE = 'http://localhost:5452', OUT = '/home/user/wt-retestR2/docs/test-evidence/R2';
const EMAIL = 'ui@example.com', PW = 'Passw0rd!long1';
const rec = (k, v) => console.log(k, JSON.stringify(v));
const shot = (page, name) => page.screenshot({ path: `${OUT}/${name}.jpg`, type: 'jpeg', quality: 70 });
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1360, height: 800 } }); const page = await ctx.newPage();
  await page.goto(BASE + '/login'); await page.fill('#email', EMAIL); await page.fill('#password', PW); await page.getByRole('button', { name: /^(log in|login|sign in)/i }).click(); await page.waitForURL(/dashboard/);
  await page.goto(BASE + '/documents'); await page.waitForLoadState('networkidle');
  execSync("fuser -k 18454/tcp || true"); await new Promise(r => setTimeout(r, 1500));
  // reload while signed in and backend down
  await page.reload(); await page.waitForTimeout(3000);
  rec('T-D6-6 reload while down: url', page.url()); rec('alert text', await page.locator('[role=alert]').allInnerTexts()); rec('retry button', await page.getByRole('button', { name: /retry/i }).count());
  await shot(page, 'T-D6-6-reload-backend-down');
  // login form while down (fresh context)
  const c2 = await browser.newContext({ viewport: { width: 1360, height: 800 } }); const p2 = await c2.newPage();
  await p2.goto(BASE + '/login'); await p2.fill('#email', EMAIL); await p2.fill('#password', PW); await p2.getByRole('button', { name: /^(log in|login|sign in)/i }).click(); await p2.waitForTimeout(3000);
  rec('T-D6-6 login while down', await p2.locator('[role=alert], .error, .form-error').allInnerTexts()); rec('body has Invalid?', (await p2.locator('body').innerText()).includes('Invalid email or password'));
  await shot(p2, 'T-D6-6-login-backend-down');
  await p2.goto(BASE + '/register'); await p2.fill('#email', 'x@example.com').catch(()=>{});
  const regTexts = await p2.locator('input').count(); 
  // restart backend and Retry
  const env = Object.assign({}, process.env);
  const child = spawn('bash', ['-c', '/tmp/claude-0/s/060320095342/scratchpad/r2/start4.sh > /tmp/claude-0/s/060320095342/scratchpad/r2/api4b.log 2>&1'], { detached: true, stdio: 'ignore' }); child.unref();
  await new Promise(r => setTimeout(r, 9000));
  const retry = page.getByRole('button', { name: /retry/i });
  if (await retry.count()) { await retry.first().click(); await page.waitForTimeout(2500); }
  rec('after backend back + Retry: url', page.url()); rec('signed in', await page.getByRole('button', { name: 'Log out' }).count());
  await shot(page, 'T-D6-6-after-retry');
  // 401 mid-session: clear cookies then navigate
  await ctx.clearCookies(); await page.goto(BASE + '/documents'); await page.waitForTimeout(2500); rec('after cookies cleared: url', page.url());
  await browser.close();
})();
