import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

// WCAG AA check (CC-075, extended for the D6 redesign): text pairs need 4.5:1, borders and
// focus rings that identify a control need 3:1. Every token is read from index.css itself.
const css = readFileSync(resolve(__dirname, '../src/index.css'), 'utf8');

function block(selector: string): Record<string, string> {
  const m = css.match(new RegExp(`${selector.replace(/[[\]'.]/g, '\\$&')}\\s*\\{([^}]*)\\}`));
  const out: Record<string, string> = {};
  for (const d of m![1].matchAll(/--([\w-]+):\s*([^;]+);/g)) out[d[1]] = d[2].trim();
  return out;
}
const light = block(':root');
const dark = { ...light, ...block(":root[data-theme='dark']") };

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

describe('the tokens exist in both themes', () => {
  it('dark overrides define the same colour tokens that light defines', () => {
    const darkOnly = block(":root[data-theme='dark']");
    const colourTokens = Object.keys(light).filter((k) => /^#|^rgb/.test(light[k]));
    const missing = colourTokens.filter((k) => !(k in darkOnly) && !['nav-outline'].includes(k));
    // a handful are intentionally shared (palette blues that already work on both)
    expect(missing, `not overridden for dark: ${missing.join(', ')}`).toEqual([]);
  });
});

describe.each([['light', light], ['dark', dark]] as const)('%s theme meets WCAG AA', (_n, t) => {
  const c = (name: string) => parse(t[name]).rgb;
  const page = c('page-bg');
  const panel = over(t['panel-bg'], page);
  const inset = over(t['surface-inset'], panel);
  const glow = over(t['glow-a'], page);
  const AA = 4.5;
  const UI = 3;

  it('body, strong, muted, link and status text on page, panel, inset and glow surfaces', () => {
    for (const bg of [page, panel, inset, glow]) {
      for (const fg of ['text-main', 'text-strong', 'text-muted', 'link', 'danger-text', 'success-text', 'warn-text']) {
        expect(ratio(c(fg), bg), `${fg} on ${bg}`).toBeGreaterThanOrEqual(AA);
      }
    }
  });
  it('status text on its alert background', () => {
    for (const k of ['danger', 'success', 'warn']) {
      expect(ratio(c(`${k}-text`), c(`${k}-bg`)), k).toBeGreaterThanOrEqual(AA);
    }
  });
  it('input text and placeholder on the input background', () => {
    expect(ratio(c('input-text'), c('input-bg'))).toBeGreaterThanOrEqual(AA);
    // the rule's own opacity counts: the placeholder is drawn over the input background
    const opacity = Number(css.match(/::placeholder\s*\{[^}]*opacity:\s*([\d.]+)/)?.[1] ?? 1);
    const drawn = over(`rgba(${c('placeholder').join(', ')}, ${opacity})`, c('input-bg'));
    expect(ratio(drawn, c('input-bg'))).toBeGreaterThanOrEqual(AA);
  });
  it('secondary button text on its background and hover background', () => {
    expect(ratio(c('text-main'), c('btn-sec-bg'))).toBeGreaterThanOrEqual(AA);
    expect(ratio(c('text-main'), c('btn-sec-hover'))).toBeGreaterThanOrEqual(AA);
  });
  it('primary button text on the fill, also on hover', () => {
    expect(ratio(c('on-primary'), c('primary'))).toBeGreaterThanOrEqual(AA);
    expect(ratio(c('on-primary'), c('primary-hover'))).toBeGreaterThanOrEqual(AA);
  });
  it('sidebar: item text on the page, hover and active backgrounds', () => {
    expect(ratio(c('text-muted'), page)).toBeGreaterThanOrEqual(AA);
    expect(ratio(c('text-main'), c('nav-hover-bg'))).toBeGreaterThanOrEqual(AA);
    expect(ratio(c('text-muted'), c('nav-hover-bg'))).toBeGreaterThanOrEqual(AA);
    expect(ratio(c('nav-active-fg'), c('nav-active-bg'))).toBeGreaterThanOrEqual(AA);
  });
  it('highlighted stat card text on its fill', () => {
    expect(ratio(c('accent-card-text'), c('accent-card-bg'))).toBeGreaterThanOrEqual(AA);
  });
  it('badge, source badge and tag chip text on their backgrounds', () => {
    const pairs: [string, string][] = [
      ['badge-ready-fg', 'badge-ready-bg'],
      ['badge-info-fg', 'badge-info-bg'],
      ['badge-pending-fg', 'badge-pending-bg'],
      ['badge-fail-fg', 'badge-fail-bg'],
      ['source-fg', 'source-bg'],
    ];
    for (const [fg, bg] of pairs) expect(ratio(c(fg), c(bg)), fg).toBeGreaterThanOrEqual(AA);
    for (const bg of [page, panel, inset]) expect(ratio(c('chip-fg'), bg), 'chip-fg').toBeGreaterThanOrEqual(AA);
    expect(ratio(c('link'), panel), 'case chip link text').toBeGreaterThanOrEqual(AA);
  });
  it('the logo, sidebar outline, control borders and focus ring are visible (3:1)', () => {
    for (const bg of [page, panel]) {
      expect(ratio(c('nav-outline'), bg), 'nav-outline').toBeGreaterThanOrEqual(UI);
      expect(ratio(c('logo'), bg), 'logo').toBeGreaterThanOrEqual(UI);
      expect(ratio(c('focus-ring'), bg), 'focus-ring').toBeGreaterThanOrEqual(UI);
      expect(ratio(c('border-strong'), bg), 'border-strong').toBeGreaterThanOrEqual(UI);
    }
    expect(ratio(c('border-strong'), c('input-bg'))).toBeGreaterThanOrEqual(UI);
    expect(ratio(c('btn-sec-border'), c('btn-sec-bg'))).toBeGreaterThanOrEqual(UI);
    expect(ratio(c('btn-sec-border'), page)).toBeGreaterThanOrEqual(UI);
    expect(ratio(c('badge-info-border'), c('badge-info-bg'))).toBeGreaterThanOrEqual(UI);
  });
});
