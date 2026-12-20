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

describe('routing and 401 handling', () => {
  it('redirects a protected route to /login when not authenticated', () => {
    mockApi({});
    window.history.pushState({}, '', '/documents');
    render(
      <Provider store={createStore()}>
        <App />
      </Provider>,
    );
    expect(window.location.pathname).toBe('/login');
    expect(screen.getByRole('heading', { name: /welcome back/i })).toBeTruthy();
  });

  it('logs the user out and returns to /login when the API answers 401', async () => {
    mockApi({
      'GET /auth/me': { status: 401, body: { detail: 'Could not validate credentials' } },
      'GET /documents': { status: 401, body: { detail: 'Could not validate credentials' } },
    });
    const store = createStore();
    store.dispatch(setCredentials({ token: 'expired' }));
    window.history.pushState({}, '', '/documents');
    render(
      <Provider store={store}>
        <App />
      </Provider>,
    );
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(false));
    expect(store.getState().auth.token).toBeNull();
    await waitFor(() => expect(window.location.pathname).toBe('/login'));
  });
});
