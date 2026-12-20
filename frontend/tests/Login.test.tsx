import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Login } from '../src/pages/Login';
import { mockApi, renderPage } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('Login page', () => {
  it('posts form-encoded credentials, stores the token and redirects', async () => {
    const { calls } = mockApi({ 'POST /auth/login': { body: { access_token: 'tok123', token_type: 'bearer' } } });
    const { store } = renderPage(<Login />, { route: '/login' });
    await userEvent.type(screen.getByLabelText(/email/i), 'a@b.com');
    await userEvent.type(screen.getByLabelText(/password/i), 'secret-pass');
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => expect(store.getState().auth.token).toBe('tok123'));
    expect(calls[0].method).toBe('POST');
    expect(calls[0].path).toBe('/auth/login');
    expect(new URLSearchParams(calls[0].body).get('username')).toBe('a@b.com');
    expect(new URLSearchParams(calls[0].body).get('password')).toBe('secret-pass');
    expect(localStorage.getItem('token')).toBe('tok123');
    expect((await screen.findByTestId('location')).textContent).toBe('/dashboard');
  });

  it('shows the server error and does not store a token on failure', async () => {
    mockApi({ 'POST /auth/login': { status: 401, body: { detail: 'Incorrect email or password' } } });
    const { store } = renderPage(<Login />, { route: '/login' });
    await userEvent.type(screen.getByLabelText(/email/i), 'a@b.com');
    await userEvent.type(screen.getByLabelText(/password/i), 'wrong');
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));

    expect(await screen.findByText('Incorrect email or password')).toBeTruthy();
    expect(store.getState().auth.token).toBeNull();
    expect(screen.queryByTestId('location')).toBeNull();
  });
});
