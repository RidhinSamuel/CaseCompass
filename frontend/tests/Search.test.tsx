import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Search } from '../src/pages/Search';
import { mockApi, renderPage, makeDoc } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const hit = (over: Record<string, unknown> = {}) => ({
  chunk_id: 'c1',
  document_id: 'd1',
  document_title: 'Doc One',
  content: 'Clause about <b>remedies</b>',
  score: 0.8123,
  chunk_index: 0,
  ...over,
});

async function ask(text = 'what remedies?') {
  await userEvent.type(screen.getByPlaceholderText(/ask a legal question/i), text);
  await userEvent.click(screen.getByRole('button', { name: /run search/i }));
}

describe('Search page (CC-072)', () => {
  it('shows a loading state, then the answer and cited passages as plain text', async () => {
    let release: (v: unknown) => void = () => {};
    const gate = new Promise((r) => { release = r; });
    const { calls } = mockApi({
      'GET /documents': { body: [makeDoc({ case_id: 'C-1' })] },
      'POST /search': async () => {
        await gate;
        return { body: { query: 'q', answer: 'Answer <i>text</i> [1]', hits: [hit()] } };
      },
    });
    renderPage(<Search />, { authed: true });
    await screen.findByRole('option', { name: 'C-1' });
    await ask();
    expect(screen.getByRole('button', { name: /searching/i })).toBeTruthy();
    release(null);
    expect(await screen.findByText('Answer <i>text</i> [1]')).toBeTruthy();
    // content is rendered as text, never as HTML
    expect(screen.getByText(/Clause about <b>remedies<\/b>/)).toBeTruthy();
    expect(document.querySelector('b')).toBeNull();
    expect(screen.getByText('Doc One', { exact: false })).toBeTruthy();
    expect(screen.getByText('Match 1 of 1')).toBeTruthy();
    // T-D1-1: the raw score is not a probability, so no percentage is shown
    expect(screen.queryByText(/81\.2%|Relevance/)).toBeNull();
    const body = JSON.parse(calls.find((c) => c.path === '/search')!.body);
    expect(body).toEqual({ query: 'what remedies?', top_k: 5 });
  });

  it('sends the selected case filter', async () => {
    const { calls } = mockApi({
      'GET /documents': { body: [makeDoc({ case_id: 'C-1' })] },
      'POST /search': { body: { query: 'q', answer: 'a', hits: [] } },
    });
    renderPage(<Search />, { authed: true });
    await screen.findByRole('option', { name: 'C-1' });
    await userEvent.selectOptions(screen.getByLabelText(/filter case id/i), 'C-1');
    await ask();
    await screen.findByText('a');
    expect(JSON.parse(calls.find((c) => c.path === '/search')!.body).case_id).toBe('C-1');
  });

  it('shows the not-found answer with zero hits', async () => {
    mockApi({
      'GET /documents': { body: [] },
      'POST /search': { body: { query: 'q', answer: 'I could not find that in your documents.', hits: [] } },
    });
    renderPage(<Search />, { authed: true });
    await ask();
    expect(await screen.findByText('I could not find that in your documents.')).toBeTruthy();
    expect(screen.getByText(/Retrieved Context Chunks \(0\)/)).toBeTruthy();
  });

  it.each([
    [429, 'You have reached the search limit for this minute. Try again in 12 seconds.'],
    [503, 'The AI service is temporarily unavailable. Please try again.'],
  ])('shows the server message for %i', async (status, detail) => {
    mockApi({
      'GET /documents': { body: [] },
      'POST /search': { status, body: { detail } },
    });
    renderPage(<Search />, { authed: true });
    await ask();
    expect((await screen.findByRole('alert')).textContent).toContain(detail);
  });
});
