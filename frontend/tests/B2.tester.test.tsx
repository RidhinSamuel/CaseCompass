// Independent tester, batch B2. Defects were written as `it.fails` with their T-B2 id (the
// body states the correct behaviour); the fixed ones are plain `it` now.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, fireEvent } from '@testing-library/react';
import { Dashboard } from '../src/pages/Dashboard';
import { CaseDetail } from '../src/pages/CaseDetail';
import { Settings } from '../src/pages/Settings';
import { mockApi, renderPage } from './helpers';
import { render as rtlRender } from '@testing-library/react';
import { Provider } from 'react-redux';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { createStore } from '../src/app/store';
import { setCredentials } from '../src/features/authSlice';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const user = { id: 'u1', email: 'a@b.com', full_name: 'Ann', is_active: true, created_at: '2026-01-01T00:00:00Z' };
const xss = '<img src=x onerror="window.__pwned=1">';

describe('B2 tester', () => {
  it('renders hostile case ids and titles as text on Dashboard and Case detail', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { body: [{ id: 'd1', user_id: 'u1', case_id: xss, title: xss, status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z' }] },
      'GET /cases': { body: [{ case_id: 'javascript:alert(1)', document_count: 1, chunk_count: 1, status_counts: { ready: 1 }, last_activity: '2026-01-01T00:00:00Z' }] },
    });
    renderPage(<Dashboard />, { authed: true });
    const card = await screen.findByRole('link', { name: /javascript:alert\(1\)/ });
    // The id stays inside the app's own route; it never becomes a javascript: URL.
    expect(card.getAttribute('href')).toBe('/cases/javascript%3Aalert(1)');
    expect(document.querySelector('img[src="x"]')).toBeNull();
    expect(screen.getAllByText(xss).length).toBe(2);
    expect((window as unknown as { __pwned?: number }).__pwned).toBeUndefined();
  });

  it('Case detail heading shows a hostile id as text', async () => {
    mockApi({ [`GET /cases/${encodeURIComponent(xss)}`]: { body: { case_id: xss, document_count: 0, chunk_count: 0, status_counts: {}, last_activity: '2026-01-01T00:00:00Z', documents: [] } } });
    const store = createStore();
    store.dispatch(setCredentials());
    rtlRender(
      <Provider store={store}>
        <MemoryRouter initialEntries={[`/cases/${encodeURIComponent(xss)}`]}>
          <Routes><Route path="/cases/:caseId" element={<CaseDetail />} /></Routes>
        </MemoryRouter>
      </Provider>,
    );
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe(xss);
    expect(document.querySelector('img[src="x"]')).toBeNull();
  });

  it('T-B2-2: when the lists fail, Dashboard shows the error but no "nothing here" empty states', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { status: 500, body: { detail: 'x' } },
      'GET /cases': { status: 500, body: { detail: 'x' } },
    });
    renderPage(<Dashboard />, { authed: true });
    await screen.findByTestId('dashboard-error');
    expect(screen.queryByTestId('cases-empty')).toBeNull();
    expect(screen.queryByTestId('documents-empty')).toBeNull();
  });

  it('T-B2-4: theme radio group follows the ARIA radio pattern (arrow keys move the choice)', async () => {
    mockApi({ 'GET /auth/me': { body: user }, 'GET /system/info': { status: 500, body: {} } });
    const { store } = renderPage(<Settings />, { authed: true });
    const light = screen.getByRole('radio', { name: /light/i });
    fireEvent.click(light);
    expect(store.getState().theme.mode).toBe('light');
    fireEvent.keyDown(light, { key: 'ArrowRight' });
    expect(store.getState().theme.mode).toBe('dark');
  });

  it('T-B2-4: only the checked theme radio is a Tab stop, and ArrowLeft wraps back', async () => {
    mockApi({ 'GET /auth/me': { body: user }, 'GET /system/info': { status: 500, body: {} } });
    const { store } = renderPage(<Settings />, { authed: true });
    const light = screen.getByRole('radio', { name: /light/i });
    const dark = screen.getByRole('radio', { name: /dark/i });
    fireEvent.click(light);
    expect([light.tabIndex, dark.tabIndex]).toEqual([0, -1]);
    fireEvent.keyDown(light, { key: 'ArrowLeft' });
    expect(store.getState().theme.mode).toBe('dark');
    expect([light.tabIndex, dark.tabIndex]).toEqual([-1, 0]);
    expect(document.activeElement).toBe(dark);
  });

  it('T-B2-5: "1 chunk" is singular on case cards', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { body: [] },
      'GET /cases': { body: [{ case_id: 'c1', document_count: 1, chunk_count: 1, status_counts: { ready: 1 }, last_activity: '2026-01-01T00:00:00Z' }] },
    });
    renderPage(<Dashboard />, { authed: true });
    expect(await screen.findByText(/1 document · 1 chunk$/)).toBeTruthy();
  });

  it('T-B2-2: counts are not shown as 0 when the lists failed', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { status: 500, body: { detail: 'x' } },
      'GET /cases': { status: 500, body: { detail: 'x' } },
    });
    renderPage(<Dashboard />, { authed: true });
    await screen.findByTestId('dashboard-error');
    expect(screen.getByTestId('count-total').textContent).not.toBe('0');
    expect(screen.getByTestId('count-failed').textContent).not.toBe('0');
  });
});

// Independent retest of T-B2-2: only one of the two lists fails.
describe('B2 retest', () => {
  const doc = { id: 'd1', user_id: 'u1', case_id: 'c1', title: 'Lease', status: 'ready', chunk_count: 3, created_at: '2026-01-01T00:00:00Z' };
  const kase = { case_id: 'c1', document_count: 1, chunk_count: 3, status_counts: { ready: 1 }, last_activity: '2026-01-01T00:00:00Z' };

  it('T-B2-2: only the cases list fails: error, real counts and documents, no "No cases yet"', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { body: [doc] },
      'GET /cases': { status: 500, body: { detail: 'x' } },
    });
    renderPage(<Dashboard />, { authed: true });
    await screen.findByTestId('dashboard-error');
    expect(await screen.findByText('Lease')).toBeTruthy();
    expect(screen.getByTestId('count-total').textContent).toBe('1');
    expect(screen.queryByTestId('cases-empty')).toBeNull();
    expect(screen.queryByTestId('documents-empty')).toBeNull();
  });

  it('T-B2-2: only the documents list fails: error, case cards, counts as a dash, no "No documents"', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { status: 500, body: { detail: 'x' } },
      'GET /cases': { body: [kase] },
    });
    renderPage(<Dashboard />, { authed: true });
    await screen.findByTestId('dashboard-error');
    expect(await screen.findByRole('link', { name: /c1/ })).toBeTruthy();
    expect(screen.getByTestId('count-total').textContent).toBe('–');
    expect(screen.queryByTestId('documents-empty')).toBeNull();
    expect(screen.queryByTestId('cases-empty')).toBeNull();
    expect(screen.getByRole('link', { name: /view all/i }).textContent).not.toMatch(/\(0\)/);
  });
});
