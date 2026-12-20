import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Register } from '../src/pages/Register';
import { mockApi, renderPage } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('Register page', () => {
  it('registers, logs in (cookie session) and redirects', async () => {
    const { calls } = mockApi({
      'POST /auth/register': { status: 201, body: { id: 'u1', email: 'a@b.com' } },
      'POST /auth/login': { body: { access_token: 'tok', token_type: 'bearer' } },
    });
    const { store } = renderPage(<Register />, { route: '/register' });
    await userEvent.type(screen.getByLabelText(/full name/i), 'Ada Lovelace');
    await userEvent.type(screen.getByLabelText(/email/i), 'a@b.com');
    await userEvent.type(screen.getByLabelText(/password/i), 'longenough1');
    await userEvent.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(true));
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(['POST /auth/register', 'POST /auth/login']);
    expect(JSON.parse(calls[0].body)).toEqual({ email: 'a@b.com', password: 'longenough1', full_name: 'Ada Lovelace' });
    expect((await screen.findByTestId('location')).textContent).toBe('/dashboard');
  });

  it('shows the server error (duplicate email) and stays on the page', async () => {
    mockApi({ 'POST /auth/register': { status: 409, body: { detail: 'Email already registered' } } });
    const { store } = renderPage(<Register />, { route: '/register' });
    await userEvent.type(screen.getByLabelText(/full name/i), 'Ada');
    await userEvent.type(screen.getByLabelText(/email/i), 'a@b.com');
    await userEvent.type(screen.getByLabelText(/password/i), 'longenough1');
    await userEvent.click(screen.getByRole('button', { name: /create account/i }));

    expect(await screen.findByText('Email already registered')).toBeTruthy();
    expect(store.getState().auth.isAuthenticated).toBe(false);
  });
});
