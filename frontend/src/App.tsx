import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { useAppDispatch, useAppSelector } from './app/hooks';
import { useGetMeQuery } from './api/apiSlice';
import { setCredentials, logout } from './features/authSlice';
import { UNREACHABLE_MESSAGE } from './utils/errors';
import { Navbar } from './components/Navbar';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { Dashboard } from './pages/Dashboard';
import { Documents } from './pages/Documents';
import { Search } from './pages/Search';
import { Settings } from './pages/Settings';
import { CaseDetail } from './pages/CaseDetail';

// Shown instead of "Loading..." when the first GET /auth/me could not reach the server (network
// error or 5xx): the stored session is kept, nothing is signed out, and the user can retry.
const Unreachable: React.FC<{ onRetry: () => void }> = ({ onRetry }) => (
  <div role="alert" className="alert-error loading-note">
    <p>{UNREACHABLE_MESSAGE}</p>
    <button type="button" className="btn-secondary" onClick={onRetry}>Retry</button>
  </div>
);

const ProtectedRoute: React.FC<{ children: React.ReactNode; unreachable?: boolean; onRetry?: () => void }> = ({ children, unreachable, onRetry }) => {
  const { isAuthenticated, checked } = useAppSelector((state) => state.auth);
  // Until the server has said whether our cookies are valid, show nothing rather
  // than bounce a signed-in user to /login on every page load.
  if (!checked) return unreachable && onRetry ? <Unreachable onRetry={onRetry} /> : <p role="status" className="muted loading-note">Loading...</p>;
  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
};

export const App: React.FC = () => {
  const dispatch = useAppDispatch();
  const { isAuthenticated, checked } = useAppSelector((state) => state.auth);
  // Asks the server who we are: succeeds when the session cookies are valid
  // (refreshing them if needed, see baseQueryWithAuth), fails with 401 otherwise.
  const { data: user, isError, error, refetch } = useGetMeQuery();
  // Only a real 401 means "signed out". A network error or 5xx says nothing about the session.
  const isUnauthorized = isError && (error as { status?: unknown } | undefined)?.status === 401;
  const unreachable = isError && !isUnauthorized;

  // Apply the chosen theme to <html>; the CSS variables do the rest.
  const themeMode = useAppSelector((state) => state.theme.mode);
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', themeMode);
  }, [themeMode]);

  useEffect(() => {
    if (user) {
      dispatch(setCredentials({ user }));
    }
  }, [user, dispatch]);

  useEffect(() => {
    if (isUnauthorized) {
      dispatch(logout());
    }
  }, [isUnauthorized, dispatch]);

  return (
    <BrowserRouter>
      <div className="app-shell">
        <a href="#main" className="skip-link">Skip to content</a>
        <Navbar />
        <main id="main" className="app-main" tabIndex={-1}>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute unreachable={unreachable} onRetry={refetch}>
                  <Dashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/documents"
              element={
                <ProtectedRoute unreachable={unreachable} onRetry={refetch}>
                  <Documents />
                </ProtectedRoute>
              }
            />
            <Route
              path="/cases/:caseId"
              element={
                <ProtectedRoute unreachable={unreachable} onRetry={refetch}>
                  <CaseDetail />
                </ProtectedRoute>
              }
            />
            <Route
              path="/search"
              element={
                <ProtectedRoute unreachable={unreachable} onRetry={refetch}>
                  <Search />
                </ProtectedRoute>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedRoute unreachable={unreachable} onRetry={refetch}>
                  <Settings />
                </ProtectedRoute>
              }
            />
            <Route
              path="*"
              element={
                checked ? (
                  <Navigate to={isAuthenticated ? '/dashboard' : '/login'} replace />
                ) : unreachable ? (
                  <Unreachable onRetry={refetch} />
                ) : (
                  <p role="status" className="muted loading-note">Loading...</p>
                )
              }
            />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
};

export default App;
