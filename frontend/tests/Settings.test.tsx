import { describe, it, expect, afterEach, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Settings } from '../src/pages/Settings';
import { Navbar } from '../src/components/Navbar';
import { THEME_STORAGE_KEY } from '../src/features/themeSlice';
import { mockApi, renderPage } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const user = { id: 'u1', email: 'a@b.com', full_name: 'Ann', is_active: true, created_at: '2026-01-01T00:00:00Z' };
const info = { embedding_model: 'emb-x', embedding_dim: 384, llm_model: 'llm-y', rerank_model: 'rr-z' };

describe('Settings and theme (CC-075)', () => {
  it('shows the profile and the models from the server (not hard-coded)', async () => {
    mockApi({ 'GET /auth/me': { body: user }, 'GET /system/info': { body: info } });
    renderPage(<Settings />, { authed: true });
    expect(await screen.findByText('a@b.com')).toBeTruthy();
    const box = await screen.findByTestId('model-info');
    expect(box.textContent).toContain('emb-x (384 dimensions)');
    expect(box.textContent).toContain('llm-y');
    expect(box.textContent).toContain('rr-z');
  });

  it('shows an error when the model info cannot be loaded', async () => {
    mockApi({ 'GET /auth/me': { body: user }, 'GET /system/info': { status: 500, body: { detail: 'x' } } });
    renderPage(<Settings />, { authed: true });
    expect(await screen.findByText(/could not load the model configuration/i)).toBeTruthy();
  });

  it('toggles light/dark, updates Redux and persists the choice', async () => {
    mockApi({ 'GET /auth/me': { body: user }, 'GET /system/info': { body: info } });
    const { store } = renderPage(<Settings />, { authed: true });
    const light = screen.getByRole('radio', { name: /light/i });
    const dark = screen.getByRole('radio', { name: /dark/i });
    // white (light) is the default theme
    expect(light.getAttribute('aria-checked')).toBe('true');
    await userEvent.click(dark);
    expect(store.getState().theme.mode).toBe('dark');
    expect(dark.getAttribute('aria-checked')).toBe('true');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    await userEvent.click(light);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('light');
  });

  it('navbar button switches the theme and labels the next state', async () => {
    mockApi({});
    const { store } = renderPage(<Navbar />, { route: '/dashboard', authed: true });
    await userEvent.click(screen.getByRole('button', { name: /switch to dark theme/i }));
    expect(store.getState().theme.mode).toBe('dark');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    expect(screen.getByRole('button', { name: /switch to light theme/i })).toBeTruthy();
  });
});
