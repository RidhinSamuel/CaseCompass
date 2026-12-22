// CC-077: every page under src/pages must be imported by at least one test file, so a new page
// cannot be added without a test (coverage of what the tests do with it is in `npm run test:coverage`).
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

const root = join(__dirname, '..');
const pages = readdirSync(join(root, 'src/pages'))
  .filter((f) => f.endsWith('.tsx'))
  .map((f) => f.replace(/\.tsx$/, ''));
const testSources = readdirSync(join(root, 'tests'))
  .filter((f) => /\.test\.tsx?$/.test(f) && f !== 'pages.covered.test.ts')
  .map((f) => readFileSync(join(root, 'tests', f), 'utf8'));

describe('page test coverage', () => {
  it('finds the pages', () => {
    expect(pages.length).toBeGreaterThanOrEqual(7);
  });
  it.each(pages)('%s has a test that imports it', (page) => {
    const re = new RegExp(`pages/${page}['"]`);
    expect(testSources.some((src) => re.test(src))).toBe(true);
  });
});
