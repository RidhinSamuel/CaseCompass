// Tester D3, T-D3-2 (fixed): the page guard must not count a comment as an import.
// The check itself now lives in pages.covered.test.ts; this file keeps the tester's original case.
import { describe, expect, it } from 'vitest';
import { importsPage } from './pageImports';

describe('T-D3-2 pages.covered.test.ts is not vacuous', () => {
  it('a comment that names a page does not count as importing it', () => {
    const source = "// see ../src/pages/Fake'\nimport { it } from 'vitest';";
    expect(importsPage(source, 'Fake')).toBe(false);
  });
});
