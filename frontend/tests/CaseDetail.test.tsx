import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { CaseDetail } from '../src/pages/CaseDetail';
import { mockApi, renderPage, makeDoc } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const detail = (over: Record<string, unknown> = {}) => ({
  case_id: 'C-1',
  document_count: 2,
  chunk_count: 7,
  status_counts: { ready: 1, failed: 1 },
  last_activity: '2026-01-02T00:00:00Z',
  documents: [
    makeDoc({ id: 'a', title: 'Contract', case_id: 'C-1', chunk_count: 7 }),
    makeDoc({ id: 'b', title: 'Scan', case_id: 'C-1', status: 'failed', chunk_count: 0, failure_reason: 'No text found.' }),
  ],
  ...over,
});
const render = (id = 'C-1') => renderPage(<CaseDetail />, { route: `/cases/${encodeURIComponent(id)}`, authed: true });
// renderPage mounts the element at the literal route, so give it a param-capable route:
import { render as rtlRender } from '@testing-library/react';
import { Provider } from 'react-redux';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { createStore } from '../src/app/store';
import { setCredentials } from '../src/features/authSlice';
function mount(id: string) {
  const store = createStore();
  store.dispatch(setCredentials());
  return rtlRender(
    <Provider store={store}>
      <MemoryRouter initialEntries={[`/cases/${encodeURIComponent(id)}`]}>
        <Routes>
          <Route path="/cases/:caseId" element={<CaseDetail />} />
        </Routes>
      </MemoryRouter>
    </Provider>,
  );
}
void render;

describe('Case detail (CC-074)', () => {
  it('shows the case documents with status and failure reason', async () => {
    const { calls } = mockApi({ 'GET /cases/C-1': { body: detail() } });
    mount('C-1');
    expect(await screen.findByRole('heading', { name: 'C-1' })).toBeTruthy();
    expect(screen.getByText('Contract')).toBeTruthy();
    expect(screen.getByText('No text found.')).toBeTruthy();
    expect(screen.getByText('1 failed')).toBeTruthy();
    expect(calls[0].credentials).toBe('include');
  });

  it('requests a case id with / ? % and spaces as one encoded path segment', async () => {
    const id = 'a/b?c%d e';
    const { fetchMock } = mockApi({});
    mount(id);
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const url = new URL((fetchMock.mock.calls[0][0] as Request).url, 'http://x');
    expect(url.pathname).toBe('/api/cases/a%2Fb%3Fc%25d%20e');
  });

  it('shows a not-found state for an unknown or foreign case (404)', async () => {
    mockApi({ 'GET /cases/nope': { status: 404, body: { detail: 'Case not found' } } });
    mount('nope');
    expect(await screen.findByTestId('case-not-found')).toBeTruthy();
    expect(screen.getByText('Case not found', { selector: 'h1' })).toBeTruthy();
  });

  it('shows a retryable error for other failures', async () => {
    let fail = true;
    mockApi({ 'GET /cases/C-1': () => (fail ? { status: 500, body: { detail: 'x' } } : { body: detail() }) });
    mount('C-1');
    await screen.findByTestId('case-error');
    fail = false;
    await userEvent.click(screen.getByRole('button', { name: /retry/i }));
    expect(await screen.findByRole('heading', { name: 'C-1' })).toBeTruthy();
  });

  it('uploads a PDF into this case (case_id is sent)', async () => {
    const { calls } = mockApi({
      'GET /cases/C-1': { body: detail() },
      'POST /documents/upload': { status: 201, body: makeDoc() },
    });
    mount('C-1');
    await screen.findByRole('heading', { name: 'C-1' });
    await userEvent.type(screen.getByLabelText('Title'), 'New doc');
    await userEvent.upload(screen.getByLabelText('PDF file'), new File(['%PDF-1.4'], 'a.pdf', { type: 'application/pdf' }));
    await userEvent.click(screen.getByRole('button', { name: 'Upload' }));
    expect(await screen.findByText(/uploaded/i)).toBeTruthy();
    const up = calls.find((c) => c.path === '/documents/upload')!;
    expect(up.body).toContain('C-1');
    expect(up.body).toContain('New doc');
    // the case is refetched after the upload
    await waitFor(() => expect(calls.filter((c) => c.path === '/cases/C-1').length).toBeGreaterThan(1));
  });

  it('search is scoped to the case and renders the answer as text', async () => {
    const { calls } = mockApi({
      'GET /cases/C-1': { body: detail() },
      'POST /search': { body: { query: 'q', answer: 'Answer <b>x</b>', hits: [
        { chunk_id: 'c1', document_id: 'a', document_title: 'Contract', content: 'clause', score: 0.5, chunk_index: 0 },
      ] } },
    });
    mount('C-1');
    await screen.findByRole('heading', { name: 'C-1' });
    await userEvent.type(screen.getByLabelText('Question'), 'what?');
    await userEvent.click(screen.getByRole('button', { name: /search case/i }));
    expect(await screen.findByText('Answer <b>x</b>')).toBeTruthy();
    expect(document.querySelector('b')).toBeNull();
    expect(JSON.parse(calls.find((c) => c.path === '/search')!.body)).toEqual({ query: 'what?', case_id: 'C-1', top_k: 5 });
  });

  it('shows a search error', async () => {
    mockApi({
      'GET /cases/C-1': { body: detail() },
      'POST /search': { status: 429, body: { detail: 'Too many searches' } },
    });
    mount('C-1');
    await screen.findByRole('heading', { name: 'C-1' });
    await userEvent.type(screen.getByLabelText('Question'), 'what?');
    await userEvent.click(screen.getByRole('button', { name: /search case/i }));
    expect(await screen.findByText('Too many searches')).toBeTruthy();
  });
});
