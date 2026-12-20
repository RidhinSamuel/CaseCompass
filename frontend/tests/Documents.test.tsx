import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest';
import { screen, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Documents } from '../src/pages/Documents';
import { mockApi, renderPage, makeDoc } from './helpers';

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
});

const listCalls = (calls: { method: string; path: string }[]) =>
  calls.filter((c) => c.method === 'GET' && c.path === '/documents').length;

describe('Documents page polling (CC-071)', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  it('polls while a document is pending and stops once all are ready', async () => {
    let n = 0;
    const { calls } = mockApi({
      'GET /documents': () => {
        n += 1;
        return { body: [makeDoc({ status: n < 3 ? 'pending' : 'ready' })] };
      },
    });
    renderPage(<Documents />, { authed: true });
    expect(await screen.findByText('pending')).toBeTruthy();

    await act(async () => { await vi.advanceTimersByTimeAsync(3100); });
    await act(async () => { await vi.advanceTimersByTimeAsync(3100); });
    expect(await screen.findByText('ready')).toBeTruthy();
    const afterReady = listCalls(calls);
    expect(afterReady).toBe(3);

    await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
    expect(listCalls(calls)).toBe(afterReady);
  });

  it('does not poll when every document is ready or failed', async () => {
    const { calls } = mockApi({
      'GET /documents': { body: [makeDoc(), makeDoc({ id: 'd2', status: 'failed' })] },
    });
    renderPage(<Documents />, { authed: true });
    await screen.findByText('failed');
    await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
    expect(listCalls(calls)).toBe(1);
  });

  it('polls while a document is processing', async () => {
    const { calls } = mockApi({ 'GET /documents': { body: [makeDoc({ status: 'processing' })] } });
    renderPage(<Documents />, { authed: true });
    await screen.findByText('processing');
    // Advance in steps so the polling timer (armed after the first render) is reached.
    for (let i = 0; i < 4 && listCalls(calls) < 2; i += 1) {
      await act(async () => { await vi.advanceTimersByTimeAsync(3100); });
    }
    expect(listCalls(calls)).toBeGreaterThanOrEqual(2);
  });
});

describe('Documents page content (CC-071)', () => {
  it('shows Retry only for failed documents and chunk counts and page report for ready ones', async () => {
    mockApi({
      'GET /documents': {
        body: [
          makeDoc({
            title: 'Ready Doc',
            chunk_count: 7,
            extraction: { page_count: 4, text_page_count: 4, scanned_pages: [], blank_pages: [], pages_with_unread_images: [] },
          }),
          makeDoc({ id: 'd2', title: 'Broken Doc', status: 'failed', chunk_count: 0 }),
        ],
      },
    });
    renderPage(<Documents />, { authed: true });
    await screen.findByText('Ready Doc');
    expect(screen.getAllByRole('button', { name: /retry/i })).toHaveLength(1);
    expect(screen.getByText('7')).toBeTruthy();
    expect(screen.getByText('4 / 4')).toBeTruthy();
  });

  it('shows the failure reason for a failed document only', async () => {
    mockApi({
      'GET /documents': {
        body: [
          makeDoc({ id: 'd1', title: 'Fine Doc' }),
          makeDoc({ id: 'd2', title: 'Broken Doc', status: 'failed', failure_reason: 'Processing failed. Try again or re-upload the document.' }),
        ],
      },
    });
    renderPage(<Documents />, { authed: true });
    await screen.findByText('Broken Doc');
    expect(screen.getAllByTestId('failure-reason')).toHaveLength(1);
    expect(screen.getByText('Processing failed. Try again or re-upload the document.')).toBeTruthy();
  });

  it('retries a failed document via POST /documents/{id}/retry', async () => {
    const { calls } = mockApi({
      'GET /documents': { body: [makeDoc({ id: 'dx', status: 'failed' })] },
      'POST /documents/dx/retry': { body: makeDoc({ id: 'dx', status: 'pending' }) },
    });
    renderPage(<Documents />, { authed: true });
    await userEvent.click(await screen.findByRole('button', { name: /retry/i }));
    await vi.waitFor(() => expect(calls.some((c) => c.path === '/documents/dx/retry')).toBe(true));
  });

  it.each([
    [413, 'File too large (max 10 MB)'],
    [415, 'Only .pdf files are supported'],
    [422, 'PDF has no extractable text'],
  ])('shows the server message for an upload error %i', async (status, detail) => {
    mockApi({
      'GET /documents': { body: [] },
      'POST /documents/upload': { status, body: { detail } },
    });
    renderPage(<Documents />, { authed: true });
    await screen.findByText(/no documents uploaded yet/i);
    await userEvent.type(screen.getByLabelText(/document title/i), 'T');
    const file = new File(['%PDF-1.4'], 'a.pdf', { type: 'application/pdf' });
    await userEvent.upload(screen.getByLabelText(/pdf file/i), file);
    await userEvent.click(screen.getByRole('button', { name: /queue ingestion job/i }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain(detail);
  });

  it('shows the server message when pasted text is rejected', async () => {
    mockApi({
      'GET /documents': { body: [] },
      'POST /documents': { status: 422, body: { detail: [{ msg: 'text too short' }] } },
    });
    renderPage(<Documents />, { authed: true });
    await screen.findByText(/no documents uploaded yet/i);
    await userEvent.click(screen.getByRole('button', { name: /paste text/i }));
    await userEvent.type(screen.getByLabelText(/document title/i), 'T');
    await userEvent.type(screen.getByLabelText(/case text content/i), 'x');
    await userEvent.click(screen.getByRole('button', { name: /queue ingestion job/i }));
    expect((await screen.findByRole('alert')).textContent).toContain('text too short');
  });
});
