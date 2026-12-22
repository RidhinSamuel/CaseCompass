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
  it('defaults to the white (light) theme when nothing is saved', () => {
    expect(initialTheme()).toBe('light');
  });
  it('does not follow an operating-system dark preference (white is the default)', () => {
    vi.stubGlobal('matchMedia', () => ({ matches: false }));
    expect(initialTheme()).toBe('light');
  });
  it('a saved choice beats the default', () => {
    saveTheme('dark');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    expect(initialTheme()).toBe('dark');
  });
  it('ignores a corrupt saved value', () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'purple');
    expect(readSavedTheme()).toBeNull();
    expect(initialTheme()).toBe('light');
  });
  it('survives storage that throws', () => {
    vi.stubGlobal('localStorage', {
      getItem: () => { throw new Error('blocked'); },
      setItem: () => { throw new Error('blocked'); },
    });
    expect(readSavedTheme()).toBeNull();
    expect(() => saveTheme('light')).not.toThrow();
    expect(initialTheme()).toBe('light');
  });
});
