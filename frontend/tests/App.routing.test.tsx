import { describe, it, expect, afterEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { Provider } from 'react-redux';
import App from '../src/App';
import { createStore } from '../src/app/store';
import { setCredentials } from '../src/features/authSlice';
import { mockApi } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const user = { id: 'u1', email: 'a@b.com', is_active: true, created_at: '2026-01-01T00:00:00Z' };
const denied = { status: 401, body: { detail: 'Could not validate credentials' } };

const renderApp = (store = createStore()) => {
  render(
    <Provider store={store}>
      <App />
    </Provider>,
  );
  return store;
};

describe('routing and session handling', () => {
  it('redirects a protected route to /login when the server says we are signed out', async () => {
    const { calls } = mockApi({ 'GET /auth/me': denied, 'POST /auth/refresh': denied });
    window.history.pushState({}, '', '/documents');
    renderApp();
    await waitFor(() => expect(window.location.pathname).toBe('/login'));
    expect(await screen.findByRole('heading', { name: /welcome back/i })).toBeTruthy();
    // One refresh attempt, then give up.
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual([
      'GET /auth/me',
      'POST /auth/refresh',
    ]);
  });

  it('restores the session on reload from the cookie (no stored token)', async () => {
    mockApi({ 'GET /auth/me': { body: user }, 'GET /documents': { body: [] } });
    window.history.pushState({}, '', '/documents');
    const store = renderApp();
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(true));
    expect(window.location.pathname).toBe('/documents');
    expect(store.getState().auth.user?.email).toBe('a@b.com');
    expect(localStorage.length).toBe(0);
  });

  it('refreshes once on a 401 and retries the request', async () => {
    let meCalls = 0;
    const { calls } = mockApi({
      'GET /auth/me': () => (++meCalls === 1 ? denied : { body: user }),
      'POST /auth/refresh': { body: { access_token: 'new', token_type: 'bearer' } },
      'GET /documents': { body: [] },
    });
    window.history.pushState({}, '', '/documents');
    const store = renderApp();
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(true));
    expect(calls.filter((c) => c.path === '/auth/refresh')).toHaveLength(1);
    expect(calls.filter((c) => c.path === '/auth/me')).toHaveLength(2);
    expect(window.location.pathname).toBe('/documents');
  });

  it('logs the user out and returns to /login when refresh also fails', async () => {
    mockApi({
      'GET /auth/me': denied,
      'GET /documents': denied,
      'POST /auth/refresh': denied,
    });
    const store = createStore();
    store.dispatch(setCredentials());
    window.history.pushState({}, '', '/documents');
    renderApp(store);
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(false));
    await waitFor(() => expect(window.location.pathname).toBe('/login'));
  });

  it('does not try to refresh after a wrong password', async () => {
    const { calls } = mockApi({
      'GET /auth/me': denied,
      'POST /auth/refresh': denied,
      'POST /auth/login': { status: 401, body: { detail: 'Invalid credentials' } },
    });
    window.history.pushState({}, '', '/login');
    renderApp();
    await waitFor(() => expect(calls.some((c) => c.path === '/auth/refresh')).toBe(true));
    const refreshesBefore = calls.filter((c) => c.path === '/auth/refresh').length;
    const { default: userEvent } = await import('@testing-library/user-event');
    await userEvent.type(screen.getByLabelText(/email/i), 'a@b.com');
    await userEvent.type(screen.getByLabelText(/password/i), 'wrong-pass');
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText('Invalid credentials')).toBeTruthy();
    expect(calls.filter((c) => c.path === '/auth/refresh')).toHaveLength(refreshesBefore);
  });
});
