import { test, expect } from '@playwright/test';

const email = `e2e-${Date.now()}@example.com`;
const password = 'correct-horse-battery';
const shot = (name: string) => ({ path: `screenshots/${name}.png`, fullPage: true });

test('register, upload, poll to ready, search, logout', async ({ page }) => {
  // Register (the app signs the new user in and redirects).
  await page.goto('/register');
  await page.getByLabel('Full Name').fill('E2E Tester');
  await page.getByLabel('Email Address').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.screenshot(shot('01-register'));
  await page.getByRole('button', { name: /create account|register|sign up/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await page.screenshot(shot('02-dashboard'));

  // Upload pasted text.
  await page.goto('/documents');
  await page.getByRole('button', { name: 'Paste text' }).click();
  await page.getByLabel('Document Title *').fill('E2E judgment');
  await page.getByLabel('Case ID / Reference (Optional)').fill('E2E-1');
  await page
    .getByLabel('Case Text Content *')
    .fill(
      'The court held that the builder must pay compensation at nine percent per annum for delay in handing over possession. The force majeure clause covers only six months.',
    );
  await page.getByRole('button', { name: /Queue Ingestion Job/ }).click();
  await expect(page.getByText('E2E judgment')).toBeVisible();

  // Status polling: the badge moves from pending/processing to ready without a reload.
  await expect(page.locator('.badge', { hasText: /^ready$/ })).toBeVisible({ timeout: 90_000 });
  await page.screenshot(shot('03-document-ready'));

  // Search (the answer comes from the CI fake LLM; the hits come from real retrieval).
  await page.goto('/search');
  await page.getByPlaceholder(/Ask a legal question/).fill('What rate of compensation for delay?');
  await page.getByRole('button', { name: 'Run Search' }).click();
  await expect(page.getByText(/FAKE-LLM-ANSWER/)).toBeVisible();
  await expect(page.getByText(/nine percent per annum/).first()).toBeVisible();
  await page.screenshot(shot('04-search-result'));

  // Logout, then a protected page redirects to login.
  await page.getByRole('button', { name: 'Log out' }).click();
  await page.goto('/documents');
  await expect(page).toHaveURL(/\/login/);
  await page.screenshot(shot('05-logged-out'));

  // Login again with the same account.
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await page.screenshot(shot('06-login'));
});
