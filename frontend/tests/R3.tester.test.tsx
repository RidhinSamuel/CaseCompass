// Retester R3, T-R3-4: the case-filter labels (first 20 characters, ellipsis, last 17) still collide
// when two long case ids differ only in the middle. Fixed in D13: a colliding label gets a short `#hash` tag.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { mockApi, renderPage } from './helpers';

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

describe('T-R3 open defects', () => {
  it('T-R3-4: long case ids that differ only in the middle get different labels', async () => {
    const a = 'Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Order-1-Bench-Final-Hearing-Notes';
    const b = 'Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Order-2-Bench-Final-Hearing-Notes';
    const doc = (id: string, c: string) => ({ id, title: 'D' + id, case_id: c, status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z', tags: [], source: 'paste' });
    mockApi({ 'GET /documents': { body: [doc('1', a), doc('2', b)] } });
    const { Search } = await import('../src/pages/Search');
    renderPage(<Search />, { route: '/search', authed: true });
    await screen.findAllByRole('option', { name: /^Writ-Petition/ });
    const labels = screen.getAllByRole('option').map((o) => o.textContent);
    expect(new Set(labels).size).toBe(labels.length);
    expect(labels.filter((l) => / #[0-9a-f]{4}$/.test(l!)).length).toBe(2);
    const values = screen.getAllByRole('option').map((o) => o.getAttribute('value'));
    expect(values).toContain(a);
    expect(values).toContain(b);
  });
});
