// Tester D6 defects T-D6-1..10, found in the redesign and fixed on the ticket branch. They were
// strict expected-failure tests (it.fails); now they are normal tests that guard the fixes.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Provider } from 'react-redux';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { createStore } from '../src/app/store';
import { setCredentials } from '../src/features/authSlice';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import userEvent from '@testing-library/user-event';
import { Login } from '../src/pages/Login';
import { App } from '../src/App';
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

describe('T-D6 defects (fixed)', () => {
  it('T-D6-3: the Logout button accessible name contains its visible text "Log out" (WCAG 2.5.3)', () => {
    renderPage(<Navbar />, { route: '/dashboard', authed: true });
    const btn = screen.getByRole('button', { name: 'Log out' });
    expect(btn.textContent).toContain('Log out');
    // no aria-label that differs from the visible text
    const label = btn.getAttribute('aria-label');
    expect(label === null || label.toLowerCase().includes('log out')).toBe(true);
  });

  it('T-D6-4: the scrollable documents table on the case page is keyboard reachable (tabindex=0)', async () => {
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

  it('T-D6-5: Documents list titles are h2/h3, not an h4 straight under the h1 (heading order)', async () => {
    mockApi({ 'GET /documents': { body: [{ id: '1', title: 'Doc', case_id: null, status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z', tags: [], source: 'paste' }] } });
    renderPage(<Documents />, { route: '/documents', authed: true });
    await screen.findByText('Doc');
    expect(document.querySelectorAll('h4').length).toBe(0);
  });

  it('T-D6-10: placeholder text (colour with the rule opacity applied) keeps 4.5:1 on the light input background', () => {
    const m = css.match(/::placeholder\s*\{[^}]*opacity:\s*([\d.]+)/);
    const op = m ? Number(m[1]) : 1;
    const fg = '#5a6080', bg = '#ffffff';
    const mixed = '#' + [1, 3, 5].map((i) => Math.round(parseInt(fg.slice(i, i + 2), 16) * op + parseInt(bg.slice(i, i + 2), 16) * (1 - op)).toString(16).padStart(2, '0')).join('');
    const [a, b] = [lum(mixed), lum(bg)].sort((x, y) => y - x);
    expect((a + 0.05) / (b + 0.05)).toBeGreaterThanOrEqual(4.5);
  });

  it('T-D6-1: the case filter select cannot grow wider than its container (max-width: 100%)', () => {
    expect(css).toMatch(/\.search-options[^{]*select[^{]*\{[^}]*max-width:\s*100%|select\.input-field\s*\{[^}]*max-width:\s*100%/);
  });

  it('T-D6-8: a print stylesheet hides the navigation', () => {
    expect(css).toMatch(/@media print[^{]*\{[\s\S]*\.sidebar[\s\S]*display:\s*none/);
  });

  it('T-D6-2: long tags wrap inside their chip instead of widening the page', () => {
    expect(css).toMatch(/\.tag-chip\s*\{[^}]*max-width:\s*100%[^}]*overflow-wrap:\s*anywhere|\.tag-chip\s*\{[^}]*overflow-wrap:\s*anywhere[^}]*max-width:\s*100%/);
  });

  it('T-D6-1: long case ids are truncated in the filter options', async () => {
    const long = 'C'.repeat(100);
    mockApi({ 'GET /documents': { body: [{ id: '1', title: 'D', case_id: long, status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z', tags: [], source: 'paste' }] } });
    const { Search } = await import('../src/pages/Search');
    renderPage(<Search />, { route: '/search', authed: true });
    const opt = await screen.findByRole('option', { name: /^C+….+$/ });
    expect(opt.textContent!.length).toBeLessThan(50);
    expect((opt as HTMLOptionElement).value).toBe(long);
  });

  it('T-D6-6: login says the server cannot be reached on a network error, not "Invalid email or password"', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch'); }));
    renderPage(<Login />, { route: '/login' });
    await userEvent.type(screen.getByLabelText('Email address'), 'a@b.com');
    await userEvent.type(screen.getByLabelText('Password'), 'pw123456789');
    await userEvent.click(screen.getByRole('button', { name: 'Sign In' }));
    expect((await screen.findByRole('alert')).textContent).toMatch(/cannot reach the server/i);
  });

  it('T-D6-6: login still says "Invalid email or password" on a 401', async () => {
    mockApi({ 'POST /auth/login': { status: 401, body: {} } });
    renderPage(<Login />, { route: '/login' });
    await userEvent.type(screen.getByLabelText('Email address'), 'a@b.com');
    await userEvent.type(screen.getByLabelText('Password'), 'pw123456789');
    await userEvent.click(screen.getByRole('button', { name: 'Sign In' }));
    expect((await screen.findByRole('alert')).textContent).toMatch(/invalid email or password/i);
  });

  it('T-D6-6: a network error on session restore keeps the stored session and offers Retry', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch'); }));
    window.history.pushState({}, '', '/documents');
    const store = createStore();
    render(<Provider store={store}><App /></Provider>);
    expect((await screen.findByRole('alert')).textContent).toMatch(/cannot reach the server/i);
    expect(screen.getByRole('button', { name: /retry/i })).toBeTruthy();
    expect(window.location.pathname).toBe('/documents');
  });

  it('T-D6-7: Escape returns focus to the Menu button', async () => {
    renderPage(<Navbar />, { route: '/dashboard', authed: true });
    const toggle = screen.getByRole('button', { name: /menu/i });
    await userEvent.click(toggle);
    screen.getByRole('link', { name: 'Search' }).focus();
    await userEvent.keyboard('{Escape}');
    expect(document.activeElement).toBe(toggle);
  });

  it('T-D6-7: following a link in the menu moves focus to the main content', async () => {
    renderPage(<><Navbar /><main id="main" tabIndex={-1}>x</main></>, { route: '/dashboard', authed: true });
    const focus = vi.spyOn(document.getElementById('main')!, 'focus');
    await userEvent.click(screen.getByRole('button', { name: /menu/i }));
    await userEvent.click(screen.getByRole('link', { name: 'Search' }));
    expect(focus).toHaveBeenCalled();
  });

  it('T-D6-7: <main> can take focus (skip link target)', async () => {
    mockApi({ 'GET /auth/me': { status: 401, body: {} }, 'POST /auth/refresh': { status: 401, body: {} } });
    window.history.pushState({}, '', '/login');
    render(<Provider store={createStore()}><App /></Provider>);
    expect(document.querySelector('main#main')?.getAttribute('tabindex')).toBe('-1');
  });

  it('T-D6-9: forced-colors mode marks the current nav item with an outline', () => {
    expect(css).toMatch(/@media \(forced-colors: active\)[\s\S]*aria-current[\s\S]*outline/);
  });
});
