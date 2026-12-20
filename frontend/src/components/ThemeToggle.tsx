import React, { useRef } from 'react';
import { Moon, Sun } from 'lucide-react';
import { useAppDispatch, useAppSelector } from '../app/hooks';
import { saveTheme, setTheme, type ThemeMode } from '../features/themeSlice';

const MODES: ThemeMode[] = ['light', 'dark'];

// Light / dark choice as a two-option radio group (Settings page).
export const ThemeToggle: React.FC = () => {
  const dispatch = useAppDispatch();
  const mode = useAppSelector((s) => s.theme.mode);
  const choose = (m: ThemeMode) => {
    dispatch(setTheme(m));
    saveTheme(m);
  };
  const group = useRef<HTMLDivElement>(null);
  // WAI-ARIA radio group: only the checked radio is a Tab stop; arrow keys move the choice
  // (and the focus) to the other radio, wrapping around.
  const onKeyDown = (e: React.KeyboardEvent, m: ThemeMode) => {
    const step = ['ArrowRight', 'ArrowDown'].includes(e.key) ? 1 : ['ArrowLeft', 'ArrowUp'].includes(e.key) ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = MODES[(MODES.indexOf(m) + step + MODES.length) % MODES.length];
    choose(next);
    group.current?.querySelector<HTMLButtonElement>(`[data-mode="${next}"]`)?.focus();
  };
  const option = (m: ThemeMode, label: string, icon: React.ReactNode) => (
    <button
      type="button"
      role="radio"
      data-mode={m}
      aria-checked={mode === m}
      tabIndex={mode === m ? 0 : -1}
      onClick={() => choose(m)}
      onKeyDown={(e) => onKeyDown(e, m)}
    >
      {icon} {label}
    </button>
  );
  return (
    <div className="theme-toggle" role="radiogroup" aria-label="Theme" ref={group}>
      {option('light', 'Light', <Sun size={16} aria-hidden="true" />)}
      {option('dark', 'Dark', <Moon size={16} aria-hidden="true" />)}
    </div>
  );
};
