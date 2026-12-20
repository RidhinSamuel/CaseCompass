import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAppDispatch, useAppSelector } from '../app/hooks';
import { logout } from '../features/authSlice';
import { saveTheme, toggleTheme } from '../features/themeSlice';
import { apiSlice, useLogoutUserMutation } from '../api/apiSlice';
import { Compass, FileText, Search, LayoutDashboard, LogOut, User, Settings, Menu, X, Sun, Moon } from 'lucide-react';

export const Navbar: React.FC = () => {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, user } = useAppSelector((state) => state.auth);

  const themeMode = useAppSelector((state) => state.theme.mode);
  const nextTheme = themeMode === 'dark' ? 'light' : 'dark';
  const handleTheme = () => {
    dispatch(toggleTheme());
    saveTheme(nextTheme);
  };

  const [logoutUser] = useLogoutUserMutation();

  const handleLogout = async () => {
    closeMenu();
    // Revokes the refresh token and clears the cookies on the server. Even if the
    // call fails (offline), sign out locally.
    await logoutUser().unwrap().catch(() => undefined);
    dispatch(logout());
    dispatch(apiSlice.util.resetApiState());
    navigate('/login');
  };

  const [open, setOpen] = useState(false);
  const closeMenu = () => setOpen(false);

  const isActive = (path: string) => location.pathname === path;

  return (
    <nav className="glass-panel navbar">
      <div className="navbar-inner">
        <Link to="/" style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', textDecoration: 'none', color: 'var(--text-strong)' }}>
          <div style={{ background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)', padding: '0.5rem', borderRadius: '10px', display: 'flex' }}>
            <Compass size={24} color="#fff" />
          </div>
          <span style={{ fontFamily: 'var(--font-heading)', fontSize: '1.4rem', fontWeight: 700, letterSpacing: '-0.02em' }}>
            Case<span style={{ color: 'var(--link)' }}>Compass</span>
          </span>
        </Link>

        {isAuthenticated && (
          <button
            type="button"
            className="btn-secondary nav-toggle"
            aria-label="Menu"
            aria-expanded={open}
            aria-controls="nav-links"
            onClick={() => setOpen((o) => !o)}
          >
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        )}

        {isAuthenticated ? (
          <div id="nav-links" data-testid="nav-links" className={`nav-links${open ? ' open' : ''}`}>
            <div className="nav-link-list" onClick={closeMenu}>
              <Link to="/dashboard" className={isActive('/dashboard') ? 'btn-primary' : 'btn-secondary'}>
                <LayoutDashboard size={16} /> Dashboard
              </Link>
              <Link to="/documents" className={isActive('/documents') ? 'btn-primary' : 'btn-secondary'}>
                <FileText size={16} /> Documents
              </Link>
              <Link to="/search" className={isActive('/search') ? 'btn-primary' : 'btn-secondary'}>
                <Search size={16} /> AI Search
              </Link>
              <Link to="/settings" className={isActive('/settings') ? 'btn-primary' : 'btn-secondary'}>
                <Settings size={16} /> Settings
              </Link>
            </div>

            <div className="nav-user">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem', color: 'var(--text-muted)' }}>
                <User size={16} color="#60a5fa" />
                <span>{user?.full_name || user?.email || 'User'}</span>
              </div>
              <button type="button" onClick={handleTheme} className="btn-secondary" style={{ padding: '0.5rem 0.75rem' }} aria-label={`Switch to ${nextTheme} theme`} title={`Switch to ${nextTheme} theme`}>
                {themeMode === 'dark' ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
              </button>
              <button onClick={handleLogout} className="btn-secondary" style={{ padding: '0.5rem 0.75rem', fontSize: '0.85rem' }} title="Logout">
                <LogOut size={16} />
              </button>
            </div>
          </div>
        ) : (
          <div className="nav-auth">
            <Link to="/login" className="btn-secondary">Login</Link>
            <Link to="/register" className="btn-primary">Register</Link>
          </div>
        )}
      </div>
    </nav>
  );
};
