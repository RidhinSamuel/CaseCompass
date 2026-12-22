// Helpers for the page-coverage guard (T-D3-2): only real import statements count.
export function stripComments(src: string): string {
  return src.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:'"`\\])\/\/.*$/gm, '$1');
}

export function importsPage(src: string, page: string): boolean {
  const re = new RegExp(`(?:^|\\n)\\s*import\\s[^;]*?from\\s*['"][^'"]*pages/${page}['"]`);
  return re.test(stripComments(src));
}
