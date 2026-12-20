import type { ReactElement } from 'react';
import { render } from '@testing-library/react';
import { Provider } from 'react-redux';
import { MemoryRouter, Routes, Route, useLocation } from 'react-router-dom';
import { vi } from 'vitest';
import { createStore } from '../src/app/store';
import { setCredentials } from '../src/features/authSlice';
import { apiSlice } from '../src/api/apiSlice';

export interface MockResponse {
  status?: number;
  body?: unknown;
  headers?: Record<string, string>;
}
export type Handler = (req: Request) => MockResponse | Promise<MockResponse>;
export interface Call {
  method: string;
  path: string;
  body: string;
  auth: string | null;
  credentials: string;
}

// Replace global fetch with a router keyed by "METHOD /path" (path without /api).
export function mockApi(routes: Record<string, Handler | MockResponse>) {
  const calls: Call[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(String(input), init);
    const path = new URL(req.url, 'http://localhost').pathname.replace(/^\/api/, '');
    const key = `${req.method} ${path}`;
    calls.push({
      method: req.method,
      path,
      body: req.method === 'GET' ? '' : await req.clone().text(),
      auth: req.headers.get('Authorization'),
      credentials: req.credentials,
    });
    const h = routes[key];
    if (!h) return new Response(JSON.stringify({ detail: `no mock for ${key}` }), { status: 404 });
    const r = typeof h === 'function' ? await h(req) : h;
    return new Response(r.status === 204 ? null : JSON.stringify(r.body ?? {}), {
      status: r.status ?? 200,
      headers: { 'Content-Type': 'application/json', ...(r.headers ?? {}) },
    });
  });
  vi.stubGlobal('fetch', fetchMock);
  return { calls, fetchMock };
}

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="location">{loc.pathname}</div>;
}

export function renderPage(
  ui: ReactElement,
  opts: { route?: string; authed?: boolean } = {},
) {
  const store = createStore();
  if (opts.authed) store.dispatch(setCredentials());
  const route = opts.route ?? '/';
  const utils = render(
    <Provider store={store}>
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route path={route} element={ui} />
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>
    </Provider>,
  );
  return { store, ...utils };
}

export const resetApi = (store: { dispatch: (a: unknown) => unknown }) =>
  store.dispatch(apiSlice.util.resetApiState());

export const makeDoc = (over: Record<string, unknown> = {}) => ({
  id: 'd1',
  user_id: 'u1',
  case_id: null,
  title: 'Doc One',
  source_filename: null,
  status: 'ready',
  chunk_count: 3,
  created_at: '2026-01-02T00:00:00Z',
  extraction: null,
  ...over,
});
