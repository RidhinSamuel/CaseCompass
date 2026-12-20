import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export type ThemeMode = 'light' | 'dark';

export const THEME_STORAGE_KEY = 'casecompass.theme';

const isMode = (v: unknown): v is ThemeMode => v === 'light' || v === 'dark';

// localStorage can throw (private mode, blocked storage): treat that as "no saved value".
export function readSavedTheme(): ThemeMode | null {
  try {
    const v = localStorage.getItem(THEME_STORAGE_KEY);
    return isMode(v) ? v : null;
  } catch {
    return null;
  }
}

export function saveTheme(mode: ThemeMode): void {
  try {
    localStorage.setItem(THEME_STORAGE_KEY, mode);
  } catch {
    /* the choice just does not survive a reload */
  }
}

// Saved choice first, then the operating system preference, then dark.
export function initialTheme(): ThemeMode {
  const saved = readSavedTheme();
  if (saved) return saved;
  try {
    if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: light)').matches) {
      return 'light';
    }
  } catch {
    /* no matchMedia */
  }
  return 'dark';
}

interface ThemeState {
  mode: ThemeMode;
}

const themeSlice = createSlice({
  name: 'theme',
  initialState: (): ThemeState => ({ mode: initialTheme() }),
  reducers: {
    setTheme: (state, action: PayloadAction<ThemeMode>) => {
      state.mode = action.payload;
    },
    toggleTheme: (state) => {
      state.mode = state.mode === 'dark' ? 'light' : 'dark';
    },
  },
});

export const { setTheme, toggleTheme } = themeSlice.actions;
export default themeSlice.reducer;
