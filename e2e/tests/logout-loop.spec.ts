import { test, expect } from '@playwright/test';

// Repeats "click Log out, then open a protected page at once" (the step that failed once in CI).
//   E2E_BASE_URL=http://localhost:5174 E2E_LOOP=100 E2E_DELAY_MS=0 E2E_WAIT_RESPONSE=0 npx playwright test logout-loop
test.skip(!process.env.E2E_LOOP, 'set E2E_LOOP=<iterations>');
const loops = Number(process.env.E2E_LOOP ?? '0');
const delay = Number(process.env.E2E_DELAY_MS ?? '0'); // informational only: set the delay in the proxy in front of the API (docs/test-evidence/D14/delay_proxy.js)
const waitResponse = process.env.E2E_WAIT_RESPONSE === '1';

test('logout then protected page, repeated', async ({ browser }) => {
  test.setTimeout(loops * 20_000 + 60_000);
  let failures = 0;
  for (let i = 0; i < loops; i++) {
    const context = await browser.newContext();
    const page = await context.newPage();
    const email = `loop-${Date.now()}-${i}@example.com`;
    const r = await page.request.post('/api/auth/register', { data: { email, password: 'correct-horse-battery', full_name: 'Loop' } });
    expect(r.status()).toBe(201);
    await page.goto('/login');
    await page.getByLabel('Email Address').fill(email);
    await page.getByLabel('Password').fill('correct-horse-battery');
    await page.getByRole('button', { name: /sign in|log in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);
    await page.goto('/documents');
    await expect(page.getByRole('button', { name: 'Log out' })).toBeVisible();
    const logoutDone = page.waitForResponse((res) => res.url().includes('/api/auth/logout'), { timeout: 15_000 }).catch(() => null);
    await page.getByRole('button', { name: 'Log out' }).click();
    if (waitResponse) await logoutDone;
    await page.goto('/documents');
    try {
      await expect(page).toHaveURL(/\/login/, { timeout: 5_000 });
    } catch {
      failures++;
      console.log(`iteration ${i}: STAYED on ${page.url()} (logout response seen: ${(await Promise.race([logoutDone, new Promise((s) => setTimeout(() => s('timeout'), 500))])) ? 'yes' : 'no'})`);
    }
    await context.close();
  }
  console.log(`RESULT loops=${loops} delay=${delay} waitResponse=${waitResponse} failures=${failures}`);
  expect(failures).toBe(0);
});
