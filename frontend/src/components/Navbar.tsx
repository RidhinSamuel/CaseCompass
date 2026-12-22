import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAppDispatch, useAppSelector } from '../app/hooks';
import { logout } from '../features/authSlice';
import { saveTheme, toggleTheme } from '../features/themeSlice';
import { apiSlice, useLogoutUserMutation } from '../api/apiSlice';
import { LogOut, Menu, X, Sun, Moon } from 'lucide-react';

// Compass mark from the design mockups; drawn in currentColor so the CSS sets its colour.
export const Logo: React.FC = () => (
  <svg width="28" height="28" viewBox="0 0 28 28" role="img" aria-label="Case Compass logo" className="logo-mark">
    <circle cx="14" cy="14" r="12" fill="none" stroke="currentColor" strokeWidth="2" />
    <path d="M14 5l3.5 9-3.5 9-3.5-9z" fill="currentColor" />
  </svg>
);

// Left sidebar when signed in (a top bar with a menu button at <= 800px); a plain top bar
// with Login / Register links when signed out.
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
  const [open, setOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const closeMenu = () => setOpen(false);
  // After a menu link is followed, keyboard focus goes to the page content (the link it sat
  // on is hidden again on small screens, which would drop focus to <body>).
  const followLink = () => {
    setOpen(false);
    document.getElementById('main')?.focus({ preventScroll: true });
  };

  const handleLogout = async () => {
    closeMenu();
    // Revokes the refresh token and clears the cookies on the server. Even if the
    // call fails (offline), sign out locally.
    await logoutUser().unwrap().catch(() => undefined);
    dispatch(logout());
    dispatch(apiSlice.util.resetApiState());
    navigate('/login');
  };

  // "Cases" is the cases section of the dashboard (there is no separate list page), so
  // the link carries a hash and the page scrolls to it once it has rendered.
  useEffect(() => {
    if (!location.hash) return;
    const t = setTimeout(() => document.getElementById(location.hash.slice(1))?.scrollIntoView?.(), 50);
    return () => clearTimeout(t);
  }, [location.pathname, location.hash]);

  // Escape closes the open mobile menu.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      setOpen(false);
      toggleRef.current?.focus();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);

  const path = location.pathname;
  const onCases = path.startsWith('/cases/') || (path === '/dashboard' && location.hash === '#cases');
  const items: { to: string; label: string; active: boolean }[] = [
    { to: '/dashboard', label: 'Dashboard', active: path === '/dashboard' && !onCases },
    { to: '/search', label: 'Search', active: path === '/search' },
    { to: '/documents', label: 'Documents', active: path === '/documents' },
    { to: '/dashboard#cases', label: 'Cases', active: onCases },
    { to: '/settings', label: 'Settings', active: path === '/settings' },
  ];

  if (!isAuthenticated) {
    return (
      <header className="topbar">
        <Link to="/" className="brand"><Logo /><span>Case Compass</span></Link>
        <nav className="nav-auth" aria-label="Account">
          <Link to="/login" className="btn-secondary">Login</Link>
          <Link to="/register" className="btn-primary">Register</Link>
        </nav>
      </header>
    );
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-head">
        <Link to="/" className="brand"><Logo /><span>Case Compass</span></Link>
        <button
          type="button"
          ref={toggleRef}
          className="btn-secondary nav-toggle"
          aria-label="Menu"
          aria-expanded={open}
          aria-controls="nav-links"
          onClick={() => setOpen((o) => !o)}
        >
          {open ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
        </button>
      </div>

      <div id="nav-links" data-testid="nav-links" className={`nav-links${open ? ' open' : ''}`}>
        <nav aria-label="Main" className="nav-link-list" onClick={followLink}>
          {items.map((i) => (
            <Link key={i.label} to={i.to} className="nav-item" aria-current={i.active ? 'page' : undefined}>
              {i.label}
            </Link>
          ))}
        </nav>

        <div className="nav-user">
          <div className="signed-in">
            Signed in as
            <span className="signed-in-name">{user?.full_name || user?.email || 'User'}</span>
          </div>
          <div className="nav-user-actions">
            <button type="button" onClick={handleTheme} className="btn-secondary btn-small" aria-label={`Switch to ${nextTheme} theme`} title={`Switch to ${nextTheme} theme`}>
              {themeMode === 'dark' ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
            </button>
            <button type="button" onClick={handleLogout} className="btn-secondary btn-small" title="Log out">
              <LogOut size={16} aria-hidden="true" /> <span>Log out</span>
            </button>
          </div>
        </div>
      </div>
    </aside>
  );
};
