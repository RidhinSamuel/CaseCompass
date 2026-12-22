import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useRegisterUserMutation, useLoginUserMutation } from '../api/apiSlice';
import { useAppDispatch } from '../app/hooks';
import { setCredentials } from '../features/authSlice';
import { errorDetail, isUnreachable, UNREACHABLE_MESSAGE } from '../utils/errors';
import { UserPlus, Mail, Lock, User, AlertCircle } from 'lucide-react';

export const Register: React.FC = () => {
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [registerUser, { isLoading: isRegistering }] = useRegisterUserMutation();
  const [loginUser, { isLoading: isLoggingIn }] = useLoginUserMutation();
  const dispatch = useAppDispatch();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      await registerUser({ email, password, full_name: fullName }).unwrap();
      await loginUser({ email, password }).unwrap();
      dispatch(setCredentials());
      navigate('/dashboard');
    } catch (err) {
      setErrorMsg(isUnreachable(err) ? UNREACHABLE_MESSAGE : errorDetail(err, 'Registration failed. Please try again.'));
    }
  };

  return (
    <div className="auth-wrap">
      <div className="card auth-card">
        <div className="auth-head">
          <div className="icon-tile">
            <UserPlus size={32} />
          </div>
          <h1>Create Account</h1>
          <p className="muted">Join Case Compass for user-isolated AI legal research.</p>
        </div>

        {errorMsg && (
          <div role="alert" className="alert-error" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1.5rem', fontSize: '0.9rem' }}>
            <AlertCircle size={18} />
            <span>{errorMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div>
            <label htmlFor="full-name" className="field-label">Full Name</label>
            <div className="input-icon">
              <input
                id="full-name"
                type="text"
                required
                className="input-field"
                placeholder="Adv. Ridhin Samuel"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                style={{ paddingLeft: '2.5rem' }}
              />
              <User size={18} aria-hidden="true" />
            </div>
          </div>

          <div>
            <label htmlFor="email" className="field-label">Email Address</label>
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
                minLength={8}
                className="input-field"
                placeholder="At least 8 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ paddingLeft: '2.5rem' }}
              />
              <Lock size={18} aria-hidden="true" />
            </div>
          </div>

          <button type="submit" disabled={isRegistering || isLoggingIn} className="btn-primary" style={{ marginTop: '0.5rem', justifyContent: 'center', padding: '0.8rem' }}>
            {isRegistering || isLoggingIn ? 'Creating account...' : 'Create Account'}
          </button>
        </form>

        <p style={{ marginTop: '2rem', textAlign: 'center', fontSize: '0.85rem', color: 'var(--text-muted)' }}>
          Already have an account?{' '}
          <Link to="/login" className="link strong">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
};
