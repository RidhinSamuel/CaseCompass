import { expect, type Page } from '@playwright/test';

// Clicks "Log out" and waits until the logout is finished, on state and not on timing:
//   1. the POST /api/auth/logout response arrived and is 204 (the server revoked the token and
//      cleared the cookies), and
//   2. the app itself moved to /login (it does that only after clearing its own state).
// Only then may a test open a protected page. Without step 1 the next page load can start while the
// server has not yet processed the logout, the old cookies still work, and the protected page
// stays open (the CI failure of run 51188792542; reproduced with a delayed logout, see
// docs/test-evidence/D14/README.md).
export async function logOut(page: Page): Promise<void> {
  const logoutResponse = page.waitForResponse(
    (r) => r.url().endsWith('/api/auth/logout') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Log out' }).click();
  expect((await logoutResponse).status()).toBe(204);
  await expect(page).toHaveURL(/\/login/);
}
