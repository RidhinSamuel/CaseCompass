// Independent tester, batch A1b: failure reason rendering and list-error handling.
// `it.fails` marks an open defect (docs/REQUIREMENTS.md, T-A1b ids): it passes while the
// defect exists and turns red once it is fixed, so the marker is removed with the fix.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import { Documents } from '../src/pages/Documents';
import { mockApi, renderPage, makeDoc } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('Documents page, A1b tester', () => {
  it('renders a hostile failure_reason as plain text (no HTML injection)', async () => {
    const hostile = '<img src=x onerror="window.__xss=1"><script>window.__xss=2</script>';
    mockApi({
      'GET /documents': { body: [makeDoc({ id: 'd1', title: 'Bad', status: 'failed', failure_reason: hostile })] },
    });
    renderPage(<Documents />, { authed: true });
    const reason = await screen.findByTestId('failure-reason');
    expect(reason.textContent).toContain(hostile);
    expect(reason.querySelector('img')).toBeNull();
    expect(reason.querySelector('script')).toBeNull();
    expect((window as unknown as { __xss?: number }).__xss).toBeUndefined();
  });

  it('shows no failure reason for a failed document when the API sends none', async () => {
    mockApi({ 'GET /documents': { body: [makeDoc({ id: 'd1', title: 'Old', status: 'failed' })] } });
    renderPage(<Documents />, { authed: true });
    await screen.findByText('Old');
    expect(screen.queryByTestId('failure-reason')).toBeNull();
  });

  // T-A1b-06: a failing list request is shown as "No documents uploaded yet".
  it.fails('does not show the empty state when the document list request fails', async () => {
    mockApi({ 'GET /documents': { status: 500, body: { detail: 'Internal server error' } } });
    renderPage(<Documents />, { authed: true });
    await waitFor(() => expect(screen.queryByText(/Loading documents/)).toBeNull());
    expect(screen.queryByText(/No documents uploaded yet/)).toBeNull();
  });
});
