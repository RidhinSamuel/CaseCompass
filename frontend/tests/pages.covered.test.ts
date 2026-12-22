// CC-077: every page under src/pages must be imported by at least one test file, so a new page
// cannot be added without a test (coverage of what the tests do with it is in `npm run test:coverage`).
// Only real import statements count: comments are stripped first (T-D3-2).
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { importsPage } from './pageImports';

const root = join(__dirname, '..');
const pages = readdirSync(join(root, 'src/pages'))
  .filter((f) => f.endsWith('.tsx'))
  .map((f) => f.replace(/\.tsx$/, ''));
const testSources = readdirSync(join(root, 'tests'))
  .filter((f) => /\.test\.tsx?$/.test(f) && f !== 'pages.covered.test.ts' && f !== 'D3.tester.test.ts')
  .map((f) => readFileSync(join(root, 'tests', f), 'utf8'));

describe('page test coverage', () => {
  it('finds the pages', () => {
    expect(pages.length).toBeGreaterThanOrEqual(7);
  });
  it.each(pages)('%s has a test that imports it', (page) => {
    expect(testSources.some((src) => importsPage(src, page))).toBe(true);
  });
  it('a comment that names a page does not count as importing it', () => {
    expect(importsPage("// see ../src/pages/Fake'\nimport { it } from 'vitest';", 'Fake')).toBe(false);
    expect(importsPage("/* import X from '../src/pages/Fake' */", 'Fake')).toBe(false);
    expect(importsPage("import Fake from '../src/pages/Fake';", 'Fake')).toBe(true);
  });
});
