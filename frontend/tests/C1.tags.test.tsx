import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, within, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { Documents } from '../src/pages/Documents';
import { CaseDetail } from '../src/pages/CaseDetail';
import { Search } from '../src/pages/Search';
import { TagInput } from '../src/components/TagInput';
import { addTag, normaliseTag, MAX_TAGS, MAX_TAG_LENGTH } from '../src/utils/tags';
import { render as rtlRender } from '@testing-library/react';
import { Provider } from 'react-redux';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { createStore } from '../src/app/store';
import { setCredentials } from '../src/features/authSlice';
import { mockApi, renderPage, makeDoc } from './helpers';

function mountCase(id: string) {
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

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('tag rules (CC-034, same as the API)', () => {
  it('trims, collapses spaces and lower-cases', () => {
    expect(normaliseTag('  Force   Majeure ')).toBe('force majeure');
  });
  it('drops blanks and duplicates, and enforces the limits', () => {
    expect(addTag([], '   ')).toEqual({ tags: [], error: null });
    expect(addTag(['a'], 'A')).toEqual({ tags: ['a'], error: null });
    expect(addTag([], 'x'.repeat(MAX_TAG_LENGTH + 1)).error).toMatch(/at most 40/);
    const full = Array.from({ length: MAX_TAGS }, (_, i) => `t${i}`);
    expect(addTag(full, 'one more').error).toMatch(/At most 10/);
    expect(addTag(full, 't1').error).toBeNull(); // a duplicate is not "one more"
  });
});

function Harness({ onSubmit }: { onSubmit?: () => void }) {
  const [tags, setTags] = useState<string[]>([]);
  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit?.(); }}>
      <TagInput tags={tags} onChange={setTags} />
      <output data-testid="value">{tags.join('|')}</output>
    </form>
  );
}

describe('TagInput', () => {
  it('splits pasted comma and line separated text into one tag each (T-C1-1)', async () => {
    renderPage(<Harness />);
    const input = screen.getByLabelText('Tags (optional)');
    await userEvent.click(input);
    await userEvent.paste('Lease, appeal,\nroof ,, Lease');
    expect(screen.getByTestId('value').textContent).toBe('lease|appeal|roof');
    expect((input as HTMLInputElement).value).toBe('');
  });

  it('has an accessible label and adds tags with Enter and comma without submitting the form', async () => {
    const submit = vi.fn();
    renderPage(<Harness onSubmit={submit} />);
    const input = screen.getByLabelText('Tags (optional)');
    await userEvent.type(input, 'Lease{Enter}Roof Repair,');
    expect(screen.getByTestId('value').textContent).toBe('lease|roof repair');
    expect(submit).not.toHaveBeenCalled();
    const list = screen.getByRole('list', { name: 'Selected tags' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect((input as HTMLInputElement).value).toBe('');
  });

  it('adds the typed text on blur, removes with the button and with Backspace', async () => {
    renderPage(<Harness />);
    const input = screen.getByLabelText('Tags (optional)');
    await userEvent.type(input, 'one{Enter}two');
    fireEvent.blur(input);
    expect(screen.getByTestId('value').textContent).toBe('one|two');
    await userEvent.click(screen.getByRole('button', { name: 'Remove tag one' }));
    expect(screen.getByTestId('value').textContent).toBe('two');
    await userEvent.type(input, '{Backspace}');
    expect(screen.getByTestId('value').textContent).toBe('');
  });

  it('shows an announced error for an over-long tag and keeps the list unchanged', async () => {
    renderPage(<Harness />);
    const input = screen.getByLabelText('Tags (optional)');
    await userEvent.type(input, `${'x'.repeat(MAX_TAG_LENGTH + 1)}{Enter}`);
    expect((await screen.findByRole('alert')).textContent).toMatch(/at most 40 characters/);
    expect(input.getAttribute('aria-invalid')).toBe('true');
    expect(screen.getByTestId('value').textContent).toBe('');
  });
});

describe('Documents page', () => {
  it('shows the source badge and tags of each document', async () => {
    mockApi({
      'GET /documents': {
        body: [
          makeDoc({ id: 'a', title: 'Uploaded one', source: 'upload', tags: ['lease', 'appeal'] }),
          makeDoc({ id: 'b', title: 'Pasted one', source: 'paste', tags: [] }),
        ],
      },
    });
    renderPage(<Documents />, { authed: true });
    await screen.findByText('Uploaded one');
    const badges = screen.getAllByTestId('source-badge').map((b) => b.textContent);
    expect(badges).toEqual(['PDF upload', 'Pasted text']);
    const tagLists = screen.getAllByRole('list', { name: 'Tags' });
    expect(tagLists).toHaveLength(1);
    expect(within(tagLists[0]).getAllByRole('listitem').map((l) => l.textContent)).toEqual(['lease', 'appeal']);
  });

  it('sends the tags of the paste form as a JSON list', async () => {
    const { calls } = mockApi({
      'GET /documents': { body: [] },
      'POST /documents': { status: 201, body: makeDoc() },
    });
    renderPage(<Documents />, { authed: true });
    await userEvent.click(screen.getByRole('button', { name: 'Paste text' }));
    await userEvent.type(screen.getByLabelText(/Document Title/), 'T');
    await userEvent.type(screen.getByLabelText(/Case Text Content/), 'some text');
    await userEvent.type(screen.getByLabelText('Tags (optional)'), 'Lease{Enter}Roof{Enter}');
    await userEvent.click(screen.getByRole('button', { name: /Queue Ingestion Job/ }));
    const post = await vi.waitFor(() => {
      const c = calls.find((x) => x.method === 'POST' && x.path === '/documents');
      if (!c) throw new Error('not yet');
      return c;
    });
    expect(JSON.parse(post.body)).toMatchObject({ title: 'T', raw_text: 'some text', tags: ['lease', 'roof'] });
    // the chips are cleared after a successful submit
    await screen.findByText(/Document uploaded/);
    expect(screen.queryByRole('list', { name: 'Selected tags' })).toBeNull();
  });

  it('sends the tags of the PDF form as repeated form fields', async () => {
    let tagsSent: string[] = [];
    mockApi({
      'GET /documents': { body: [] },
      'POST /documents/upload': async (req) => {
        tagsSent = (await req.formData()).getAll('tags') as string[];
        return { status: 201, body: makeDoc({ source: 'upload', extraction: null }) };
      },
    });
    renderPage(<Documents />, { authed: true });
    await userEvent.type(screen.getByLabelText(/Document Title/), 'T');
    await userEvent.upload(
      screen.getByLabelText(/PDF File/),
      new File(['%PDF-1.4'], 'a.pdf', { type: 'application/pdf' }),
    );
    await userEvent.type(screen.getByLabelText('Tags (optional)'), 'Appeal{Enter}lease');
    await userEvent.click(screen.getByRole('button', { name: /Queue Ingestion Job/ }));
    await screen.findByText(/Document uploaded/);
    expect(tagsSent).toEqual(['appeal', 'lease']); // the unfinished "lease" was added on blur
  });
});

describe('Case detail and Search pages', () => {
  it('shows source and tags of the case documents and of the search hits', async () => {
    mockApi({
      'GET /cases/C1': {
        body: {
          case_id: 'C1', document_count: 1, chunk_count: 2, status_counts: { ready: 1 },
          last_activity: '2026-01-02T00:00:00Z',
          documents: [makeDoc({ title: 'Case doc', case_id: 'C1', source: 'upload', tags: ['roof'] })],
        },
      },
      'POST /search': {
        body: {
          query: 'q', answer: 'A [1]',
          hits: [{
            chunk_id: 'c1', document_id: 'd1', document_title: 'Case doc', content: 'text',
            score: 0.9, chunk_index: 0, source: 'upload', tags: ['roof'],
          }],
        },
      },
    });
    mountCase('C1');
    await screen.findByText('Case doc');
    expect(screen.getAllByTestId('source-badge')[0].textContent).toBe('PDF upload');
    expect(screen.getByRole('list', { name: 'Tags' }).textContent).toBe('roof');
    expect(screen.getByLabelText('Tags (optional)')).toBeTruthy(); // upload form has the tag input
    await userEvent.type(screen.getByLabelText('Question'), 'q');
    await userEvent.click(screen.getByRole('button', { name: 'Search case' }));
    const result = await screen.findByTestId('case-search-result');
    expect(within(result).getByTestId('source-badge').textContent).toBe('PDF upload');
    expect(within(result).getByRole('list', { name: 'Tags' }).textContent).toBe('roof');
  });

  it('shows source and tags on search hits', async () => {
    mockApi({
      'GET /documents': { body: [] },
      'POST /search': {
        body: {
          query: 'q', answer: 'A',
          hits: [{
            chunk_id: 'c1', document_id: 'd1', document_title: 'Pasted doc', content: 'text',
            score: 0.5, chunk_index: 0, source: 'paste', tags: ['a', 'b'],
          }],
        },
      },
    });
    renderPage(<Search />, { authed: true });
    await userEvent.type(screen.getByRole('textbox'), 'q');
    await userEvent.click(screen.getByRole('button', { name: /search/i }));
    await screen.findByText(/Pasted doc/);
    expect(screen.getByTestId('source-badge').textContent).toBe('Pasted text');
    expect(screen.getByRole('list', { name: 'Tags' }).textContent).toBe('ab');
  });
});
