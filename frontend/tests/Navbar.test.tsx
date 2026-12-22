import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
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
    await userEvent.click(screen.getByRole('button', { name: 'Log out' }));
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(false));
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(['POST /auth/logout']);
    expect(calls[0].credentials).toBe('include');
    expect((await screen.findByTestId('location')).textContent).toBe('/login');
  });

  it('signs out locally even if the logout call fails', async () => {
    mockApi({ 'POST /auth/logout': { status: 500, body: { detail: 'boom' } } });
    const { store } = renderPage(<Navbar />, { route: '/dashboard', authed: true });
    await userEvent.click(screen.getByRole('button', { name: 'Log out' }));
    await waitFor(() => expect(store.getState().auth.isAuthenticated).toBe(false));
  });
});

describe('Sidebar navigation (D6 redesign)', () => {
  it('lists Dashboard, Search, Documents, Cases and Settings inside a labelled nav landmark', () => {
    renderPage(<Navbar />, { route: '/dashboard', authed: true });
    const nav = screen.getByRole('navigation', { name: 'Main' });
    const names = within(nav).getAllByRole('link').map((a) => a.textContent);
    expect(names).toEqual(['Dashboard', 'Search', 'Documents', 'Cases', 'Settings']);
  });

  it('marks only the current page with aria-current', () => {
    renderPage(<Navbar />, { route: '/documents', authed: true });
    const current = screen.getAllByRole('link').filter((a) => a.getAttribute('aria-current') === 'page');
    expect(current.map((a) => a.textContent)).toEqual(['Documents']);
  });

  it('marks Cases (not Dashboard) as current on a case page', () => {
    renderPage(<Navbar />, { route: '/cases/C-1', authed: true });
    const current = screen.getAllByRole('link').filter((a) => a.getAttribute('aria-current') === 'page');
    expect(current.map((a) => a.textContent)).toEqual(['Cases']);
  });

  it('shows who is signed in', () => {
    const { store } = renderPage(<Navbar />, { route: '/dashboard', authed: true });
    expect(store.getState().auth.isAuthenticated).toBe(true);
    expect(screen.getByText(/Signed in as/)).toBeTruthy();
  });

  it('the menu button is keyboard operable and Escape closes the open menu', async () => {
    renderPage(<Navbar />, { route: '/dashboard', authed: true });
    const toggle = screen.getByRole('button', { name: /menu/i });
    toggle.focus();
    await userEvent.keyboard('{Enter}');
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    await userEvent.keyboard('{Escape}');
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
  });

  it('choosing a link closes the menu', async () => {
    renderPage(<Navbar />, { route: '/dashboard', authed: true });
    const toggle = screen.getByRole('button', { name: /menu/i });
    await userEvent.click(toggle);
    await userEvent.click(screen.getByRole('link', { name: 'Search' }));
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
  });

  it('signed out: shows only the brand and Login / Register, no menu', () => {
    renderPage(<Navbar />, { route: '/login' });
    expect(screen.getByRole('link', { name: 'Login' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Register' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: /menu/i })).toBeNull();
  });
});
