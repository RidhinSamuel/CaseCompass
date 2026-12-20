import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { useAppDispatch, useAppSelector } from './app/hooks';
import { useGetMeQuery } from './api/apiSlice';
import { setCredentials, logout } from './features/authSlice';
import { Navbar } from './components/Navbar';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { Dashboard } from './pages/Dashboard';
import { Documents } from './pages/Documents';
import { Search } from './pages/Search';
import { Settings } from './pages/Settings';
import { CaseDetail } from './pages/CaseDetail';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, checked } = useAppSelector((state) => state.auth);
  // Until the server has said whether our cookies are valid, show nothing rather
  // than bounce a signed-in user to /login on every page load.
  if (!checked) return <p role="status" style={{ padding: '2rem', textAlign: 'center' }}>Loading...</p>;
  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
};

export const App: React.FC = () => {
  const dispatch = useAppDispatch();
  const { isAuthenticated, checked } = useAppSelector((state) => state.auth);
  // Asks the server who we are: succeeds when the session cookies are valid
  // (refreshing them if needed, see baseQueryWithAuth), fails with 401 otherwise.
  const { data: user, isError } = useGetMeQuery();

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
    if (isError) {
      dispatch(logout());
    }
  }, [isError, dispatch]);

  return (
    <BrowserRouter>
      <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
        <Navbar />
        <main style={{ flex: 1 }}>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <Dashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/documents"
              element={
                <ProtectedRoute>
                  <Documents />
                </ProtectedRoute>
              }
            />
            <Route
              path="/cases/:caseId"
              element={
                <ProtectedRoute>
                  <CaseDetail />
                </ProtectedRoute>
              }
            />
            <Route
              path="/search"
              element={
                <ProtectedRoute>
                  <Search />
                </ProtectedRoute>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedRoute>
                  <Settings />
                </ProtectedRoute>
              }
            />
            <Route
              path="*"
              element={
                checked ? (
                  <Navigate to={isAuthenticated ? '/dashboard' : '/login'} replace />
                ) : (
                  <p role="status" style={{ padding: '2rem', textAlign: 'center' }}>Loading...</p>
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
