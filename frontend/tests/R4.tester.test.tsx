// Retester R4, T-R4-4 (fixed in D16: colliding labels are numbered ` #1`, ` #2`): the D13 fix for T-R3-4 appends `#<first 4 hex digits of FNV-1a>`; 16 bits collide
// (birthday: about 50 % at 300 colliding ids). Two ids whose shortened label AND tag are equal still show the
// same option label. `av` and `dv` below are the first such pair in a two-letter search.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { mockApi, renderPage } from './helpers';

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

describe('T-R4 open defects', () => {
  it('T-R4-4: two long case ids whose label and 16-bit tag are equal still get different labels', async () => {
    const mk = (n: string) => `Writ-Petition-Civil-No-12345-of-2020-Delhi-High-Court-Order-${n}-Bench-Final-Hearing-Notes`;
    const doc = (id: string, c: string) => ({ id, title: 'D' + id, case_id: c, status: 'ready', chunk_count: 1, created_at: '2026-01-01T00:00:00Z', tags: [], source: 'paste' });
    mockApi({ 'GET /documents': { body: [doc('1', mk('av')), doc('2', mk('dv'))] } });
    const { Search } = await import('../src/pages/Search');
    renderPage(<Search />, { route: '/search', authed: true });
    await screen.findAllByRole('option', { name: /^Writ-Petition/ });
    const labels = screen.getAllByRole('option').map((o) => o.textContent);
    expect(new Set(labels).size).toBe(labels.length);
    expect(labels.filter((l) => / #[12]$/.test(l!)).length).toBe(2);
  });
});
