import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useGetCasesQuery, useGetDocumentsQuery, useGetMeQuery } from '../api/apiSlice';
import { StatusBadge } from '../components/StatusBadge';
import { FileText, Search, ArrowRight, Clock, PlusCircle, Briefcase, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { POLL_INTERVAL_MS } from './Documents';

const ACTIVE = ['pending', 'processing'];
const STATUS_ORDER = ['ready', 'processing', 'pending', 'failed'];

export const Dashboard: React.FC = () => {
  const { data: user } = useGetMeQuery();
  // Poll only while some document is still being processed (same rule as Documents).
  const [pollingInterval, setPollingInterval] = useState(0);
  const docsQ = useGetDocumentsQuery(undefined, { pollingInterval });
  const casesQ = useGetCasesQuery(undefined, { pollingInterval });
  const documents = docsQ.data ?? [];
  const cases = casesQ.data ?? [];

  const hasActive = documents.some((d) => ACTIVE.includes(d.status));
  useEffect(() => {
    setPollingInterval(hasActive ? POLL_INTERVAL_MS : 0);
  }, [hasActive]);

  const count = (pred: (s: string) => boolean) => documents.filter((d) => pred(d.status)).length;
  const ready = count((s) => s === 'ready');
  const inProgress = count((s) => ACTIVE.includes(s));
  const failed = count((s) => s === 'failed');
  const chunks = documents.reduce((sum, d) => sum + (d.chunk_count || 0), 0);
  const loading = docsQ.isLoading || casesQ.isLoading;
  const listError = docsQ.isError || casesQ.isError;
  // While loading, or when the lists failed, no number is shown (a count of 0 would be
  // made up, not read from data).
  const val = (n: number) => (docsQ.isLoading ? '…' : docsQ.isError ? '–' : n);

  return (
    <div className="page-wrap" style={{ maxWidth: '1200px' }}>
      <div className="glass-panel page-header">
        <div>
          <h1 style={{ fontSize: '1.8rem', fontWeight: 700 }}>Welcome back, {user?.full_name || 'Counsel'}</h1>
          <p className="muted" style={{ marginTop: '0.4rem', fontSize: '0.95rem' }}>
            Your cases and documents. Everything shown here belongs to your account only.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
          <Link to="/documents" className="btn-primary"><PlusCircle size={18} aria-hidden="true" /> Upload Case File</Link>
          <Link to="/search" className="btn-secondary"><Search size={18} aria-hidden="true" /> AI Research</Link>
        </div>
      </div>

      {listError && (
        <div role="alert" data-testid="dashboard-error" className="alert-error" style={{ marginBottom: '1.5rem', display: 'flex', justifyContent: 'space-between', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <span>Could not load your dashboard data.</span>
          <button type="button" className="btn-secondary" onClick={() => { docsQ.refetch(); casesQ.refetch(); }}>Retry</button>
        </div>
      )}

      <section aria-label="Document counts" className="stat-grid">
        <div className="glass-panel stat-card">
          <p className="stat-label"><FileText size={14} aria-hidden="true" /> Documents</p>
          <p className="stat-value" data-testid="count-total">{val(documents.length)}</p>
          <p className="muted" style={{ fontSize: '0.8rem' }}>{val(chunks)} searchable {chunks === 1 ? 'chunk' : 'chunks'}</p>
        </div>
        <div className="glass-panel stat-card">
          <p className="stat-label"><CheckCircle2 size={14} aria-hidden="true" /> Ready</p>
          <p className="stat-value" data-testid="count-ready">{val(ready)}</p>
        </div>
        <div className="glass-panel stat-card">
          <p className="stat-label"><Clock size={14} aria-hidden="true" /> In progress</p>
          <p className="stat-value" data-testid="count-progress">{val(inProgress)}</p>
        </div>
        <div className="glass-panel stat-card">
          <p className="stat-label"><AlertTriangle size={14} aria-hidden="true" /> Failed</p>
          <p className="stat-value" data-testid="count-failed">{val(failed)}</p>
          {failed > 0 && (
            <Link to="/documents" className="link" style={{ fontSize: '0.85rem' }}>Review and retry</Link>
          )}
        </div>
      </section>

      <section className="glass-panel" style={{ padding: '1.5rem', marginBottom: '2rem' }} aria-labelledby="cases-heading">
        <h2 id="cases-heading" style={{ fontSize: '1.25rem', fontWeight: 600, marginBottom: '1rem' }}>
          <Briefcase size={18} aria-hidden="true" /> Cases
        </h2>
        {casesQ.isLoading ? (
          <p role="status" className="muted">Loading cases...</p>
        ) : casesQ.isError ? null : cases.length === 0 ? (
          <p data-testid="cases-empty" className="muted">
            No cases yet. Give a document a Case ID when you upload it and the case appears here.
          </p>
        ) : (
          <div className="case-grid">
            {cases.map((c) => (
              <Link key={c.case_id} to={`/cases/${encodeURIComponent(c.case_id)}`} className="glass-panel glass-panel-interactive case-card">
                <strong style={{ fontSize: '1.05rem' }}>{c.case_id}</strong>
                <p className="muted" style={{ fontSize: '0.85rem', marginTop: '0.25rem' }}>
                  {c.document_count} {c.document_count === 1 ? 'document' : 'documents'} · {c.chunk_count} {c.chunk_count === 1 ? 'chunk' : 'chunks'}
                </p>
                <div className="status-chips">
                  {STATUS_ORDER.filter((s) => c.status_counts[s]).map((s) => (
                    <StatusBadge key={s} status={s} count={c.status_counts[s]} />
                  ))}
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="glass-panel" style={{ padding: '1.5rem' }} aria-labelledby="recent-heading">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', gap: '1rem', flexWrap: 'wrap' }}>
          <h2 id="recent-heading" style={{ fontSize: '1.25rem', fontWeight: 600 }}>Recent documents</h2>
          <Link to="/documents" className="link" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}>
            View all ({val(documents.length)}) <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </div>
        {loading && documents.length === 0 ? (
          <p role="status" className="muted">Loading documents...</p>
        ) : docsQ.isError ? null : documents.length === 0 ? (
          <div data-testid="documents-empty" style={{ textAlign: 'center', padding: '2rem 1rem' }}>
            <p className="muted" style={{ marginBottom: '1rem' }}>No documents uploaded yet.</p>
            <Link to="/documents" className="btn-primary"><PlusCircle size={18} aria-hidden="true" /> Upload Document</Link>
          </div>
        ) : (
          <div className="table-scroll">
            <table className="doc-table">
              <caption className="sr-only">Five most recent documents</caption>
              <thead>
                <tr><th scope="col">Title</th><th scope="col">Case</th><th scope="col">Chunks</th><th scope="col">Status</th><th scope="col">Uploaded</th></tr>
              </thead>
              <tbody>
                {documents.slice(0, 5).map((d) => (
                  <tr key={d.id}>
                    <td style={{ fontWeight: 500, overflowWrap: 'anywhere' }}>{d.title}</td>
                    <td className="muted">
                      {d.case_id ? <Link className="link" to={`/cases/${encodeURIComponent(d.case_id)}`}>{d.case_id}</Link> : 'No case'}
                    </td>
                    <td>{d.chunk_count}</td>
                    <td><StatusBadge status={d.status} /></td>
                    <td className="muted">{new Date(d.created_at).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
