import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Dashboard } from '../src/pages/Dashboard';
import { mockApi, renderPage, makeDoc } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const user = { id: 'u1', email: 'a@b.com', full_name: 'Ann', is_active: true, created_at: '2026-01-01T00:00:00Z' };
const caseRow = (over: Record<string, unknown> = {}) => ({
  case_id: 'C-1',
  document_count: 3,
  chunk_count: 9,
  status_counts: { ready: 2, failed: 1 },
  last_activity: '2026-01-02T00:00:00Z',
  ...over,
});

describe('Dashboard (CC-073)', () => {
  it('shows counts by status from data, cases with counts, and recent documents', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { body: [
        makeDoc({ id: 'a', status: 'ready', chunk_count: 4, case_id: 'C-1' }),
        makeDoc({ id: 'b', status: 'ready', chunk_count: 5, case_id: 'C-1' }),
        makeDoc({ id: 'c', status: 'failed', chunk_count: 0, title: 'Broken', case_id: 'C-1' }),
        makeDoc({ id: 'd', status: 'processing', chunk_count: 0, title: 'Busy' }),
      ] },
      'GET /cases': { body: [caseRow()] },
    });
    renderPage(<Dashboard />, { authed: true });
    expect((await screen.findByTestId('count-total')).textContent).toBe('4');
    expect(screen.getByTestId('count-ready').textContent).toBe('2');
    expect(screen.getByTestId('count-progress').textContent).toBe('1');
    expect(screen.getByTestId('count-failed').textContent).toBe('1');
    // failed documents link to where they can be retried
    expect(screen.getByRole('link', { name: /review and retry/i }).getAttribute('href')).toBe('/documents');
    // case card links to the case detail with an encoded id
    await screen.findByText('3 documents · 9 chunks');
    const card = screen.getAllByRole('link', { name: /C-1/ }).find((l) => l.className.includes('case-card'))!;
    expect(card.getAttribute('href')).toBe('/cases/C-1');
    expect(within(card).getByText('3 documents · 9 chunks')).toBeTruthy();
    expect(within(card).getByText('2 ready')).toBeTruthy();
    expect(within(card).getByText('1 failed')).toBeTruthy();
    expect(screen.getByText('Busy')).toBeTruthy();
  });

  it('no longer shows claims that are not derived from data', async () => {
    mockApi({ 'GET /auth/me': { body: user }, 'GET /documents': { body: [] }, 'GET /cases': { body: [] } });
    renderPage(<Dashboard />, { authed: true });
    await screen.findByTestId('documents-empty');
    expect(document.body.textContent).not.toMatch(/100% Enforced|RabbitMQ workers|384-dim/i);
  });

  it('encodes a case id with special characters in the link', async () => {
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': { body: [] },
      'GET /cases': { body: [caseRow({ case_id: 'a/b?c%d e' })] },
    });
    renderPage(<Dashboard />, { authed: true });
    const card = await screen.findByRole('link', { name: /a\/b\?c%d e/ });
    expect(card.getAttribute('href')).toBe('/cases/a%2Fb%3Fc%25d%20e');
  });

  it('shows loading, then empty states', async () => {
    let release: (v: unknown) => void = () => {};
    const gate = new Promise((r) => { release = r; });
    mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': async () => { await gate; return { body: [] }; },
      'GET /cases': async () => { await gate; return { body: [] }; },
    });
    renderPage(<Dashboard />, { authed: true });
    expect(screen.getAllByRole('status').length).toBeGreaterThan(0);
    release(null);
    expect(await screen.findByTestId('cases-empty')).toBeTruthy();
    expect(screen.getByTestId('documents-empty')).toBeTruthy();
  });

  it('shows an error with a working Retry', async () => {
    let fail = true;
    const { calls } = mockApi({
      'GET /auth/me': { body: user },
      'GET /documents': () => (fail ? { status: 500, body: { detail: 'x' } } : { body: [] }),
      'GET /cases': () => (fail ? { status: 500, body: { detail: 'x' } } : { body: [] }),
    });
    renderPage(<Dashboard />, { authed: true });
    const alert = await screen.findByTestId('dashboard-error');
    fail = false;
    await userEvent.click(within(alert).getByRole('button', { name: /retry/i }));
    await screen.findByTestId('cases-empty');
    expect(screen.queryByTestId('dashboard-error')).toBeNull();
    expect(calls.every((c) => c.credentials === 'include')).toBe(true);
  });
});
