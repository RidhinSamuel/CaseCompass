import { test, expect } from '@playwright/test';
import { logOut } from './helpers';

// Production compose (docker-compose.prod.yml) over HTTPS with a self-signed certificate:
//   E2E_BASE_URL=https://localhost E2E_IGNORE_HTTPS_ERRORS=1 E2E_TLS=1 npx playwright test tls
// Screenshots (JPEG) go to E2E_SHOT_DIR (default screenshots/).
test.skip(process.env.E2E_TLS !== '1', 'needs the production compose stack (E2E_TLS=1)');

const email = `tls-${Date.now()}@example.com`;
const password = 'correct-horse-battery';
const dir = process.env.E2E_SHOT_DIR ?? 'screenshots';
const shot = (name: string) => ({ path: `${dir}/${name}.jpg`, type: 'jpeg' as const, quality: 70 });

test('HTTPS: register, upload, search, Secure cookies, HSTS, metrics hidden', async ({ page, context }) => {
  await page.setViewportSize({ width: 1200, height: 800 });
  const response = await page.goto('/register');
  expect(page.url().startsWith('https://')).toBe(true);
  expect(response!.headers()['strict-transport-security']).toContain('max-age=31536000');
  await page.getByLabel('Full Name').fill('TLS Tester');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.screenshot(shot('01-register-https'));
  await page.getByRole('button', { name: /create account|register|sign up/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await page.screenshot(shot('02-dashboard'));

  // Both auth cookies are Secure and httpOnly.
  const cookies = await context.cookies();
  const auth = cookies.filter((c) => c.name === 'cc_access' || c.name === 'cc_refresh');
  expect(auth.map((c) => c.name).sort()).toEqual(['cc_access', 'cc_refresh']);
  for (const c of auth) {
    expect(c.secure).toBe(true);
    expect(c.httpOnly).toBe(true);
  }

  await page.goto('/documents');
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel('Document Title *').fill('TLS judgment');
  await page.getByLabel('Case ID / Reference (Optional)').fill('TLS-1');
  await page
    .getByLabel('Case Text Content *')
    .fill('The court held that the builder must pay compensation at nine percent per annum for delay in handing over possession. The force majeure clause covers only six months.');
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await expect(page.getByText('TLS judgment')).toBeVisible();
  await expect(page.locator('.badge', { hasText: /^ready$/ })).toBeVisible({ timeout: 90_000 });
  await page.screenshot(shot('03-document-ready'));

  await page.goto('/search');
  await page.getByPlaceholder(/Ask a legal question/).fill('What rate of compensation for delay?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await expect(page.getByText(/FAKE-LLM-ANSWER/)).toBeVisible();
  await expect(page.getByText(/nine percent per annum/).first()).toBeVisible();
  await page.screenshot(shot('04-search-result'));

  // /metrics is not served through nginx.
  const m = await page.request.get('/metrics');
  expect(m.status()).toBe(404);

  await logOut(page);
  // Both auth cookies are gone from the browser, and a protected page now redirects to the login form.
  const left = (await context.cookies()).filter((c) => c.name === 'cc_access' || c.name === 'cc_refresh');
  expect(left).toEqual([]);
  await page.goto('/documents');
  await expect(page).toHaveURL(/\/login/);
  await page.screenshot(shot('05-logged-out'));
});
