import React from 'react';
import { useGetMeQuery, useGetSystemInfoQuery } from '../api/apiSlice';
import { ThemeToggle } from '../components/ThemeToggle';
import { Settings as SettingsIcon, User, Shield, Cpu, Palette } from 'lucide-react';

const H3: React.CSSProperties = { fontSize: '1.1rem', fontWeight: 600, marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' };

export const Settings: React.FC = () => {
  const { data: user } = useGetMeQuery();
  const info = useGetSystemInfoQuery();

  return (
    <div className="page-wrap" style={{ maxWidth: '800px' }}>
      <div className="glass-panel" style={{ padding: '2rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '2rem' }}>
          <SettingsIcon size={22} aria-hidden="true" />
          <h1 style={{ fontSize: '1.5rem', fontWeight: 700 }}>Account & System Settings</h1>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
          <section aria-labelledby="appearance-heading">
            <h2 id="appearance-heading" style={H3}><Palette size={18} aria-hidden="true" /> Appearance</h2>
            <div className="glass-panel" style={{ padding: '1.25rem', background: 'var(--surface-inset)' }}>
              <ThemeToggle />
              <p className="muted" style={{ fontSize: '0.85rem', marginTop: '0.75rem' }}>
                Saved in this browser only. Until you choose, the theme follows your system setting.
              </p>
            </div>
          </section>

          <section aria-labelledby="profile-heading">
            <h2 id="profile-heading" style={H3}><User size={18} aria-hidden="true" /> Profile Details</h2>
            <div className="glass-panel" style={{ padding: '1.25rem', background: 'var(--surface-inset)' }}>
              <div className="settings-row">
                <span className="muted">Name:</span>
                <span style={{ fontWeight: 500 }}>{user?.full_name || 'N/A'}</span>
                <span className="muted">Email:</span>
                <span style={{ fontWeight: 500 }}>{user?.email}</span>
                <span className="muted">Account ID:</span>
                <span className="muted" style={{ fontFamily: 'monospace', fontSize: '0.85rem' }}>{user?.id}</span>
              </div>
            </div>
          </section>

          <section aria-labelledby="models-heading">
            <h2 id="models-heading" style={H3}><Cpu size={18} aria-hidden="true" /> Active RAG Models</h2>
            <div className="glass-panel" style={{ padding: '1.25rem', background: 'var(--surface-inset)' }}>
              {info.isLoading ? (
                <p role="status" className="muted">Loading...</p>
              ) : info.isError || !info.data ? (
                <p role="alert" className="alert-error">Could not load the model configuration.</p>
              ) : (
                <div className="settings-row" data-testid="model-info">
                  <span className="muted">Embeddings:</span>
                  <span>{info.data.embedding_model} ({info.data.embedding_dim} dimensions)</span>
                  <span className="muted">Re-ranker:</span>
                  <span>{info.data.rerank_model}</span>
                  <span className="muted">Answer model:</span>
                  <span>{info.data.llm_model}</span>
                </div>
              )}
            </div>
          </section>

          <section aria-labelledby="isolation-heading">
            <h2 id="isolation-heading" style={H3}><Shield size={18} aria-hidden="true" /> Data Isolation</h2>
            <div className="glass-panel muted" style={{ padding: '1.25rem', background: 'var(--surface-inset)', fontSize: '0.9rem', lineHeight: 1.6 }}>
              Documents, chunks and search queries are filtered by your user ID{' '}
              <strong style={{ color: 'var(--text-strong)', overflowWrap: 'anywhere' }}>{user?.id}</strong> in every database query.
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};
