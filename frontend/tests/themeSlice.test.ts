import { describe, it, expect, afterEach, vi } from 'vitest';
import reducer, {
  setTheme,
  toggleTheme,
  initialTheme,
  saveTheme,
  readSavedTheme,
  THEME_STORAGE_KEY,
} from '../src/features/themeSlice';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('themeSlice reducer (CC-075)', () => {
  it('setTheme sets the mode', () => {
    expect(reducer({ mode: 'dark' }, setTheme('light'))).toEqual({ mode: 'light' });
  });
  it('toggleTheme flips between dark and light', () => {
    expect(reducer({ mode: 'dark' }, toggleTheme())).toEqual({ mode: 'light' });
    expect(reducer({ mode: 'light' }, toggleTheme())).toEqual({ mode: 'dark' });
  });
});

describe('initial theme', () => {
  it('defaults to dark when nothing is saved and there is no preference', () => {
    expect(initialTheme()).toBe('dark');
  });
  it('follows prefers-color-scheme: light when nothing is saved', () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true }));
    expect(initialTheme()).toBe('light');
  });
  it('a saved choice beats the system preference', () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true }));
    saveTheme('dark');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    expect(initialTheme()).toBe('dark');
  });
  it('ignores a corrupt saved value', () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'purple');
    expect(readSavedTheme()).toBeNull();
    expect(initialTheme()).toBe('dark');
  });
  it('survives storage that throws', () => {
    vi.stubGlobal('localStorage', {
      getItem: () => { throw new Error('blocked'); },
      setItem: () => { throw new Error('blocked'); },
    });
    expect(readSavedTheme()).toBeNull();
    expect(() => saveTheme('light')).not.toThrow();
    expect(initialTheme()).toBe('dark');
  });
});
