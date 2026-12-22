import { defineConfig } from '@playwright/test';

// Runs against the compose stack (nginx on :5173 proxies /api to the backend).
export default defineConfig({
  testDir: './tests',
  timeout: 120_000,
  expect: { timeout: 30_000 },
  workers: 1,
  reporter: [['list']],
  outputDir: 'test-results',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    browserName: 'chromium',
    // The production-compose test (tests/tls.spec.ts) uses a self-signed certificate.
    ignoreHTTPSErrors: process.env.E2E_IGNORE_HTTPS_ERRORS === '1',
    launchOptions: process.env.E2E_CHROMIUM ? { executablePath: process.env.E2E_CHROMIUM } : {},
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
});
