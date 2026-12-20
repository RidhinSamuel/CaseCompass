import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Navbar } from '../src/components/Navbar';
import { mockApi, renderPage } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('Navbar (responsive menu, CC-076)', () => {
  it('has a menu toggle that opens and closes the link list', async () => {
    renderPage(<Navbar />, { route: '/dashboard', authed: true });
    const toggle = screen.getByRole('button', { name: /menu/i });
    const links = screen.getByTestId('nav-links');
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(links.className).not.toContain('open');
    await userEvent.click(toggle);
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(links.className).toContain('open');
    await userEvent.click(toggle);
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(links.className).not.toContain('open');
  });
});

describe('Navbar logout', () => {
  it('calls POST /auth/logout, clears the session and goes to /login', async () => {
    const { calls } = mockApi({ 'POST /auth/logout': { status: 204 } });
    const { store } = renderPage(<Navbar />, { route: '/dashboard', authed: true });
    await userEvent.click(screen.getByTitle('Logout'));
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(false));
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(['POST /auth/logout']);
    expect(calls[0].credentials).toBe('include');
    expect((await screen.findByTestId('location')).textContent).toBe('/login');
  });

  it('signs out locally even if the logout call fails', async () => {
    mockApi({ 'POST /auth/logout': { status: 500, body: { detail: 'boom' } } });
    const { store } = renderPage(<Navbar />, { route: '/dashboard', authed: true });
    await userEvent.click(screen.getByTitle('Logout'));
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(false));
  });
});
