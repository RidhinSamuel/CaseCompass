import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useLoginUserMutation } from '../api/apiSlice';
import { useAppDispatch } from '../app/hooks';
import { setCredentials } from '../features/authSlice';
import { errorDetail, isUnreachable, UNREACHABLE_MESSAGE } from '../utils/errors';
import { LogIn, Mail, Lock, AlertCircle } from 'lucide-react';

export const Login: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [loginUser, { isLoading }] = useLoginUserMutation();
  const dispatch = useAppDispatch();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      await loginUser({ email, password }).unwrap();
      dispatch(setCredentials());
      navigate('/dashboard');
    } catch (err) {
      setErrorMsg(isUnreachable(err) ? UNREACHABLE_MESSAGE : errorDetail(err, 'Invalid email or password'));
    }
  };

  return (
    <div className="auth-wrap">
      <div className="card auth-card">
        <div className="auth-head">
          <div className="icon-tile">
            <LogIn size={32} />
          </div>
          <h1>Welcome back</h1>
          <p className="muted">Sign in to access your judicial documents and RAG search.</p>
        </div>

        {errorMsg && (
          <div role="alert" className="alert-error" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1.5rem', fontSize: '0.9rem' }}>
            <AlertCircle size={18} />
            <span>{errorMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div>
            <label htmlFor="email" className="field-label">Email address</label>
            <div className="input-icon">
              <input
                id="email"
                type="email"
                required
                className="input-field"
                placeholder="advocate@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                style={{ paddingLeft: '2.5rem' }}
              />
              <Mail size={18} aria-hidden="true" />
            </div>
          </div>

          <div>
            <label htmlFor="password" className="field-label">Password</label>
            <div className="input-icon">
              <input
                id="password"
                type="password"
                required
                className="input-field"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ paddingLeft: '2.5rem' }}
              />
              <Lock size={18} aria-hidden="true" />
            </div>
          </div>

          <button type="submit" disabled={isLoading} className="btn-primary" style={{ marginTop: '0.5rem', justifyContent: 'center', padding: '0.8rem' }}>
            {isLoading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <p style={{ marginTop: '2rem', textAlign: 'center', fontSize: '0.85rem', color: 'var(--text-muted)' }}>
          Don't have an account?{' '}
          <Link to="/register" className="link strong">
            Register now
          </Link>
        </p>
      </div>
    </div>
  );
};
