import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Navbar } from '../src/components/Navbar';
import { renderPage } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('Navbar (responsive menu, CC-076)', () => {
  it('has a menu toggle that opens and closes the link list', async () => {
    renderPage(<Navbar />, { route: '/dashboard', token: 't' });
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
