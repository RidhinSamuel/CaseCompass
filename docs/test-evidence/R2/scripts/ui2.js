const { chromium } = require('playwright');
const fs = require('fs');
const BASE = 'http://localhost:5452';
const OUT = '/home/user/wt-retestR2/docs/test-evidence/R2';
const EMAIL = 'ui@example.com', PW = 'Passw0rd!long1';
const rec = (k, v) => console.log(k, JSON.stringify(v));
const shot = (page, name, full=false) => page.screenshot({ path: `${OUT}/${name}.jpg`, type: 'jpeg', quality: 70, fullPage: full });
async function login(page) { await page.goto(BASE + '/login'); await page.fill('#email', EMAIL); await page.fill('#password', PW); await page.getByRole('button', { name: /^(log in|login|sign in)/i }).click(); await page.waitForURL(/dashboard/); }
const active = (page) => page.evaluate(() => { const a = document.activeElement; return a ? `${a.tagName}${a.id ? '#' + a.id : ''}${a.getAttribute('aria-label') ? '[' + a.getAttribute('aria-label') + ']' : ''}${a.tagName==='A'||a.tagName==='BUTTON' ? ':' + a.textContent.trim().slice(0, 20) : ''}` : null; });
(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const mk = async (w, extra = {}) => { const ctx = await browser.newContext({ viewport: { width: w, height: 800 }, ...extra }); const page = await ctx.newPage(); return [ctx, page]; };
  // T-D6-1 details at 320 and 1360
  for (const w of [320, 1360]) {
    const [ctx, page] = await mk(w); await login(page); await page.goto(BASE + '/search'); await page.waitForLoadState('networkidle');
    const info = await page.evaluate(() => { const s = document.querySelector('#case-filter'); const opts = [...s.options].map(o => ({ t: o.textContent, title: o.title, v: o.value })); return { selectWidth: Math.round(s.getBoundingClientRect().width), vw: innerWidth, longOpt: opts.find(o => o.v.startsWith('LONG')) }; });
    rec(`T-D6-1 select @${w}`, info);
    if (w === 320) await shot(page, 'T-D6-1-search-320-long-case-id');
    await ctx.close();
  }
  // T-D6-2 documents chip at 320
  { const [ctx, page] = await mk(320); await login(page); await page.goto(BASE + '/documents'); await page.waitForLoadState('networkidle');
    rec('T-D6-2 documents @320', await page.evaluate(() => { const chip = [...document.querySelectorAll('.tag-chip')].find(c => c.textContent.includes('tttttttt')); const r = chip.getBoundingClientRect(); return { overflow: document.documentElement.scrollWidth - innerWidth, chipRight: Math.round(r.right), chipH: Math.round(r.height), vw: innerWidth }; }));
    await shot(page, 'T-D6-2-documents-320-40char-tag'); await ctx.close(); }
  // T-D6-7 menu keyboard at 320
  { const [ctx, page] = await mk(320); await login(page); await page.goto(BASE + '/search'); await page.waitForLoadState('networkidle');
    const menu = page.getByRole('button', { name: 'Menu' });
    await menu.focus(); await page.keyboard.press('Enter'); await page.waitForTimeout(200);
    rec('T-D6-7 menu open, aria-expanded', await menu.getAttribute('aria-expanded'));
    await page.keyboard.press('Tab'); rec('focus after Tab into menu', await active(page));
    await page.keyboard.press('Escape'); await page.waitForTimeout(200);
    rec('T-D6-7 after Escape focus', await active(page)); rec('expanded', await menu.getAttribute('aria-expanded'));
    await page.keyboard.press('Space'); await page.waitForTimeout(200);
    await page.keyboard.press('Tab'); await page.keyboard.press('Tab');
    rec('focus on 2nd link', await active(page));
    await page.keyboard.press('Enter'); await page.waitForTimeout(500);
    rec('T-D6-7 after following link, url', page.url()); rec('focus after link', await active(page));
    rec('main tabindex', await page.evaluate(() => { const m = document.querySelector('main'); return { id: m.id, tabindex: m.getAttribute('tabindex'), isActive: document.activeElement === m }; }));
    // skip link
    await page.goto(BASE + '/documents'); await page.waitForLoadState('networkidle');
    await page.keyboard.press('Tab'); rec('skip link focused', await active(page)); await page.keyboard.press('Enter'); await page.waitForTimeout(200);
    rec('after skip link activate', await active(page)); await page.keyboard.press('Tab'); rec('next Tab', await active(page));
    // menu open then widen window
    await page.setViewportSize({ width: 320, height: 800 }); await page.getByRole('button', { name: 'Menu' }).click(); await shot(page, 'T-D6-7-menu-open-320');
    await page.setViewportSize({ width: 1360, height: 800 }); await page.waitForTimeout(300);
    rec('menu visible after widen', await page.locator('[data-testid=nav-links]').isVisible());
    await ctx.close(); }
  // T-D6-8 print
  { const [ctx, page] = await mk(1360); await login(page); await page.goto(BASE + '/search'); await page.fill('textarea, input[type=text], input:not([type])', 'interest on arrears ' + Math.random()); await page.getByRole('button', { name: /search|ask/i }).first().click(); await page.waitForSelector('text=/Match 1 of/i', { timeout: 30000 }).catch(() => {}); await page.waitForTimeout(500);
    await page.emulateMedia({ media: 'print' });
    rec('T-D6-8 print visibility', await page.evaluate(() => { const vis = (s) => { const e = document.querySelector(s); return e ? getComputedStyle(e).display : 'absent'; }; return { sidebar: vis('.sidebar'), topbar: vis('.topbar'), searchCard: vis('.search-card'), skip: vis('.skip-link'), buttons: [...document.querySelectorAll('button')].filter(b => getComputedStyle(b).display !== 'none').map(b => b.textContent.trim().slice(0, 15)), bodyBg: getComputedStyle(document.body).backgroundColor, bodyBefore: getComputedStyle(document.body, '::before').display, bodyAfter: getComputedStyle(document.body, '::after').display, color: getComputedStyle(document.body).color, mainPad: getComputedStyle(document.querySelector('main')).paddingLeft }; }));
    await page.pdf({ path: '/tmp/claude-0/s/060320095342/scratchpad/r2/print.pdf', format: 'A4' });
    await page.screenshot({ path: `${OUT}/T-D6-8-print-view.jpg`, type: 'jpeg', quality: 70, fullPage: true });
    await ctx.close(); }
  // T-D6-9 forced colors
  { const [ctx, page] = await mk(1360, { forcedColors: 'active' }); await login(page); await page.goto(BASE + '/documents'); await page.waitForLoadState('networkidle');
    rec('T-D6-9 forced colors nav', await page.evaluate(() => [...document.querySelectorAll('.nav-item')].map(n => { const s = getComputedStyle(n); return { t: n.textContent, cur: n.getAttribute('aria-current'), outline: s.outlineStyle + ' ' + s.outlineWidth, borderLeft: s.borderLeftStyle + ' ' + s.borderLeftWidth + ' ' + s.borderLeftColor, bg: s.backgroundColor, fw: s.fontWeight }; })));
    await shot(page, 'T-D6-9-forced-colors-documents'); await page.goto(BASE + '/search'); await page.waitForLoadState('networkidle'); await shot(page, 'T-D6-9-forced-colors-search');
    rec('forced colors inputs/buttons borders', await page.evaluate(() => { const f = (s) => { const e = document.querySelector(s); if (!e) return null; const c = getComputedStyle(e); return c.borderTopStyle + ' ' + c.borderTopWidth; }; return { input: f('input'), select: f('select'), btn: f('button.btn-primary, button[type=submit]'), badge: f('.badge') }; }));
    await ctx.close(); }
  // T-D6-10 placeholder contrast
  for (const theme of ['light', 'dark']) {
    const [ctx, page] = await mk(1360); await ctx.addInitScript((t) => { try { localStorage.setItem('casecompass.theme', t); } catch {} }, theme);
    await page.goto(BASE + '/login'); await page.waitForLoadState('networkidle');
    const r = await page.evaluate(() => { const e = document.querySelector('#email'); const c = getComputedStyle(e, '::placeholder'); const bg = getComputedStyle(e).backgroundColor; return { color: c.color, opacity: c.opacity, inputOpacity: getComputedStyle(e).opacity, bg, ph: e.placeholder }; });
    const lum = (rgb) => { const a = rgb.match(/[\d.]+/g).map(Number).slice(0, 3).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; };
    // effective: composite placeholder with opacity over the actual page background (screenshot pixel)
    const pxbg = await page.evaluate(() => getComputedStyle(document.querySelector('#email').closest('.card, form, body') || document.body).backgroundColor);
    const op = parseFloat(r.opacity) * parseFloat(r.inputOpacity);
    const fg = r.color.match(/[\d.]+/g).map(Number).slice(0, 3); const bgc = (r.bg.startsWith('rgba(0, 0, 0, 0)') ? [255, 255, 255] : r.bg.match(/[\d.]+/g).map(Number).slice(0, 3));
    const comp = fg.map((v, i) => Math.round(v * op + bgc[i] * (1 - op)));
    const L1 = lum(`rgb(${comp})`), L2 = lum(`rgb(${bgc})`); const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    rec(`T-D6-10 ${theme}`, { ...r, effectiveRatioOverInputBg: ratio.toFixed(2) });
    await ctx.close();
  }
  await browser.close();
})();
