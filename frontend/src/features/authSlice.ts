import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface User {
  id: string;
  email: string;
  full_name?: string | null;
  is_active: boolean;
  created_at: string;
}

// The session lives in httpOnly cookies that JavaScript cannot read, so no token
// is kept here or in localStorage. `isAuthenticated` is learned from the server
// (GET /auth/me on load, or a successful login); `checked` is false until then.
interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  checked: boolean;
}

const initialState: AuthState = {
  user: null,
  isAuthenticated: false,
  checked: false,
};

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    // The server has accepted our cookies (login, or /auth/me succeeded).
    setCredentials: (state, action: PayloadAction<{ user?: User } | undefined>) => {
      state.isAuthenticated = true;
      state.checked = true;
      if (action.payload?.user) {
        state.user = action.payload.user;
      }
    },
    setUser: (state, action: PayloadAction<User>) => {
      state.user = action.payload;
    },
    logout: (state) => {
      state.user = null;
      state.isAuthenticated = false;
      state.checked = true;
    },
  },
});

export const { setCredentials, setUser, logout } = authSlice.actions;
export default authSlice.reducer;
