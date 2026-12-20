import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

// WCAG AA check (CC-075): text pairs of both themes read from index.css.
const css = readFileSync(resolve(__dirname, '../src/index.css'), 'utf8');

function block(selector: string): Record<string, string> {
  const m = css.match(new RegExp(`${selector.replace(/[[\]'.]/g, '\\$&')}\\s*\\{([^}]*)\\}`));
  const out: Record<string, string> = {};
  for (const d of m![1].matchAll(/--([\w-]+):\s*([^;]+);/g)) out[d[1]] = d[2].trim();
  return out;
}
const dark = block(':root');
const light = { ...dark, ...block(":root[data-theme='light']") };

type RGB = [number, number, number];
function parse(v: string): { rgb: RGB; a: number } {
  const hex = v.match(/^#([0-9a-f]{6})$/i);
  if (hex) {
    const n = parseInt(hex[1], 16);
    return { rgb: [(n >> 16) & 255, (n >> 8) & 255, n & 255], a: 1 };
  }
  const m = v.match(/rgba?\(([^)]+)\)/)!;
  const p = m[1].split(',').map((x) => parseFloat(x));
  return { rgb: [p[0], p[1], p[2]], a: p[3] ?? 1 };
}
const over = (top: string, under: RGB): RGB => {
  const t = parse(top);
  return t.rgb.map((c, i) => Math.round(c * t.a + under[i] * (1 - t.a))) as RGB;
};
const lum = ([r, g, b]: RGB) => {
  const f = (c: number) => { const s = c / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
};
const ratio = (a: RGB, b: RGB) => {
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

describe.each([['dark', dark], ['light', light]] as const)('%s theme meets WCAG AA (4.5:1)', (_n, t) => {
  const page = parse(t['bg-dark']).rgb;
  const panel = over(t['panel-bg'], page);
  const inset = over(t['surface-inset'], panel);
  const text = (name: string) => parse(t[name]).rgb;

  it('body, strong and muted text on page, panel and inset surfaces', () => {
    for (const bg of [page, panel, inset]) {
      for (const fg of ['text-main', 'text-strong', 'text-muted', 'link', 'danger-text', 'success-text', 'warn-text']) {
        expect(ratio(text(fg), bg), `${fg} on ${bg}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });
  it('input text on input background', () => {
    expect(ratio(text('input-text'), over(t['input-bg'], panel))).toBeGreaterThanOrEqual(4.5);
  });
  it('secondary button text on its background', () => {
    expect(ratio(text('text-main'), over(t['btn-sec-bg'], panel))).toBeGreaterThanOrEqual(4.5);
  });
  it('primary button: white on both gradient stops', () => {
    for (const k of ['primary-btn-from', 'primary-btn-to']) {
      expect(ratio([255, 255, 255], text(k))).toBeGreaterThanOrEqual(4.5);
    }
  });
  it('badge text on badge backgrounds', () => {
    const tints: Record<string, string> = {
      'badge-blue-fg': 'rgba(59, 130, 246, 0.2)',
      'badge-green-fg': 'rgba(34, 197, 94, 0.2)',
      'badge-amber-fg': 'rgba(245, 158, 11, 0.2)',
      'badge-red-fg': 'rgba(239, 68, 68, 0.15)',
    };
    for (const [fg, tint] of Object.entries(tints)) {
      expect(ratio(text(fg), over(tint, panel)), fg).toBeGreaterThanOrEqual(4.5);
    }
  });
});
