// Tester D3, T-D3-2: pages.covered.test.ts decides "a test imports this page" with a regex over the raw
// text of the test files, so a comment (or a string) that merely contains `pages/Foo'` satisfies it.
// `it.fails` is the Vitest equivalent of a strict xfail: it turns red once the guard is fixed
// (then delete this file).
import { describe, expect, it } from 'vitest';

describe('T-D3-2 pages.covered.test.ts is vacuous', () => {
  it.fails('a comment that names a page does not count as importing it', () => {
    const page = 'Fake';
    const source = "// see ../src/pages/Fake'\nimport { it } from 'vitest';";
    const re = new RegExp(`pages/${page}['"]`); // the exact expression used by pages.covered.test.ts
    expect(re.test(source)).toBe(false);
  });
});
