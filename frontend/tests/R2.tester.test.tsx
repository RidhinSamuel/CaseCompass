// Retester R2: defects found while retesting D6 (T-R2-5). Strict expected-failure (it.fails): when the
// defect is fixed this test starts passing and vitest reports it as failing, so remove `.fails` then.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { mockApi, renderPage } from './helpers';

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

describe('T-R2 open defects', () => {
  it.fails('T-R2-5: two long case ids that share their first 40 characters stay tell-apart-able in the filter', async () => {
    const prefix = 'Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Bench-';
    const doc = (id: string, c: string) => ({ id, title: 'D' + id, case_id: c, status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z', tags: [], source: 'paste' });
    mockApi({ 'GET /documents': { body: [doc('1', prefix + 'A'), doc('2', prefix + 'B')] } });
    const { Search } = await import('../src/pages/Search');
    renderPage(<Search />, { route: '/search', authed: true });
    await screen.findAllByRole('option', { name: /^Writ-Petition/ });
    const labels = screen.getAllByRole('option').map((o) => o.textContent);
    expect(new Set(labels).size).toBe(labels.length);
  });
});
