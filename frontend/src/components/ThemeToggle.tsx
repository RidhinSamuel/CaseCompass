import React from 'react';
import { Moon, Sun } from 'lucide-react';
import { useAppDispatch, useAppSelector } from '../app/hooks';
import { saveTheme, setTheme, type ThemeMode } from '../features/themeSlice';

// Light / dark choice as a two-option radio group (Settings page).
export const ThemeToggle: React.FC = () => {
  const dispatch = useAppDispatch();
  const mode = useAppSelector((s) => s.theme.mode);
  const choose = (m: ThemeMode) => {
    dispatch(setTheme(m));
    saveTheme(m);
  };
  const option = (m: ThemeMode, label: string, icon: React.ReactNode) => (
    <button type="button" role="radio" aria-checked={mode === m} onClick={() => choose(m)}>
      {icon} {label}
    </button>
  );
  return (
    <div className="theme-toggle" role="radiogroup" aria-label="Theme">
      {option('light', 'Light', <Sun size={16} aria-hidden="true" />)}
      {option('dark', 'Dark', <Moon size={16} aria-hidden="true" />)}
    </div>
  );
};
