import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Provider } from 'react-redux';
import { store, createStore } from '../src/app/store';
import { THEME_STORAGE_KEY } from '../src/features/themeSlice';
import App from '../src/App';

describe('Frontend App Smoke Test', () => {
  it('renders navbar brand title', () => {
    render(
      <Provider store={store}>
        <App />
      </Provider>
    );
    expect(screen.getByText('Case Compass')).toBeDefined();
    expect(screen.getByRole('img', { name: 'Case Compass logo' })).toBeDefined();
  });
});

describe('theme on <html> (D6)', () => {
  it('applies the white (light) theme by default', () => {
    localStorage.clear();
    render(<Provider store={createStore()}><App /></Provider>);
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
  });

  it('applies a saved dark choice after a reload (new store reads localStorage)', () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'dark');
    render(<Provider store={createStore()}><App /></Provider>);
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
    localStorage.clear();
  });
});
