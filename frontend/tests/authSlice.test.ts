import { describe, it, expect } from 'vitest';
import authReducer, { logout, setCredentials } from '../src/features/authSlice';

describe('authSlice', () => {
  it('starts unchecked and signed out', () => {
    const state = authReducer(undefined, { type: 'init' });
    expect(state).toEqual({ user: null, isAuthenticated: false, checked: false });
  });

  it('marks the session authenticated on login and clears it on logout, never touching localStorage', () => {
    localStorage.clear();
    let state = authReducer(undefined, setCredentials());
    expect(state.isAuthenticated).toBe(true);
    expect(state.checked).toBe(true);
    expect(localStorage.length).toBe(0);

    state = authReducer(state, logout());
    expect(state.isAuthenticated).toBe(false);
    expect(state.user).toBeNull();
    expect(state.checked).toBe(true);
    expect(localStorage.length).toBe(0);
  });
});
