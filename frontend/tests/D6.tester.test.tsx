// Tester D6: strict expected-failure tests for defects found in the redesign. Each uses it.fails,
// so the suite stays green now and turns red (remove `.fails`) the moment the defect is fixed.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Provider } from 'react-redux';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { createStore } from '../src/app/store';
import { setCredentials } from '../src/features/authSlice';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Navbar } from '../src/components/Navbar';
import { CaseDetail } from '../src/pages/CaseDetail';
import { Documents } from '../src/pages/Documents';
import { mockApi, renderPage } from './helpers';

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });
const css = readFileSync(resolve(__dirname, '../src/index.css'), 'utf8');
const lum = (hex: string) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};

describe('T-D6 defects (expected to fail until fixed)', () => {
  it.fails('T-D6-3: the Logout button accessible name contains its visible text "Log out" (WCAG 2.5.3)', () => {
    renderPage(<Navbar />, { route: '/dashboard', authed: true });
    const btn = screen.getByTitle('Logout');
    expect((btn.getAttribute('aria-label') || '').toLowerCase()).toContain('log out');
  });

  it.fails('T-D6-4: the scrollable documents table on the case page is keyboard reachable (tabindex=0)', async () => {
    mockApi({
      'GET /cases/C1': { body: { case_id: 'C1', document_count: 1, chunk_count: 1, status_counts: { ready: 1 }, documents: [{ id: '1', title: 'Case doc', status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z', tags: [], source: 'paste' }] } },
      'GET /documents': { body: [] },
    });
    const store = createStore();
    store.dispatch(setCredentials());
    render(<Provider store={store}><MemoryRouter initialEntries={['/cases/C1']}><Routes><Route path="/cases/:caseId" element={<CaseDetail />} /></Routes></MemoryRouter></Provider>);
    await screen.findByText('Case doc');
    const scroller = document.querySelector('.table-scroll');
    expect(scroller?.getAttribute('tabindex')).toBe('0');
  });

  it.fails('T-D6-5: Documents list titles are h2/h3, not an h4 straight under the h1 (heading order)', async () => {
    mockApi({ 'GET /documents': { body: [{ id: '1', title: 'Doc', case_id: null, status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z', tags: [], source: 'paste' }] } });
    renderPage(<Documents />, { route: '/documents', authed: true });
    await screen.findByText('Doc');
    expect(document.querySelectorAll('h4').length).toBe(0);
  });

  it.fails('T-D6-10: placeholder text (colour with the rule opacity applied) keeps 4.5:1 on the light input background', () => {
    const op = Number(css.match(/::placeholder\s*\{[^}]*opacity:\s*([\d.]+)/)![1]);
    const fg = '#5a6080', bg = '#ffffff';
    const mixed = '#' + [1, 3, 5].map((i) => Math.round(parseInt(fg.slice(i, i + 2), 16) * op + parseInt(bg.slice(i, i + 2), 16) * (1 - op)).toString(16).padStart(2, '0')).join('');
    const [a, b] = [lum(mixed), lum(bg)].sort((x, y) => y - x);
    expect((a + 0.05) / (b + 0.05)).toBeGreaterThanOrEqual(4.5);
  });

  it.fails('T-D6-1: the case filter select cannot grow wider than its container (max-width: 100%)', () => {
    expect(css).toMatch(/\.search-options[^{]*select[^{]*\{[^}]*max-width:\s*100%|select\.input-field\s*\{[^}]*max-width:\s*100%/);
  });

  it.fails('T-D6-8: a print stylesheet hides the navigation', () => {
    expect(css).toMatch(/@media print[^{]*\{[\s\S]*\.sidebar[\s\S]*display:\s*none/);
  });
});
