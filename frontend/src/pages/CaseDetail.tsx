import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  useGetCaseQuery,
  useSearchCasesMutation,
  useUploadDocumentMutation,
} from '../api/apiSlice';
import { StatusBadge } from '../components/StatusBadge';
import { TagInput } from '../components/TagInput';
import { SourceBadge, TagChips } from '../components/DocMeta';
import { errorDetail } from '../utils/errors';
import { ArrowLeft, Upload, Search as SearchIcon } from 'lucide-react';
import { POLL_INTERVAL_MS } from './Documents';

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const ACTIVE = ['pending', 'processing'];
const STATUS_ORDER = ['ready', 'processing', 'pending', 'failed'];

export const CaseDetail: React.FC = () => {
  // react-router has already decoded the URL segment, so this is the real case id.
  const { caseId = '' } = useParams<{ caseId: string }>();
  const [pollingInterval, setPollingInterval] = useState(0);
  const { data, isLoading, isError, error, refetch } = useGetCaseQuery(caseId, { pollingInterval });
  const hasActive = !!data?.documents.some((d) => ACTIVE.includes(d.status));
  useEffect(() => {
    setPollingInterval(hasActive ? POLL_INTERVAL_MS : 0);
  }, [hasActive]);

  // Upload into this case
  const [uploadDocument, { isLoading: uploading }] = useUploadDocumentMutation();
  const [title, setTitle] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [tags, setTags] = useState<string[]>([]);
  const [uploadMsg, setUploadMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const onUpload = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formEl = e.currentTarget;
    setUploadMsg(null);
    if (!file) return setUploadMsg({ ok: false, text: 'Please choose a PDF file.' });
    if (file.size > MAX_FILE_BYTES) return setUploadMsg({ ok: false, text: 'File too large (max 10 MB).' });
    const form = new FormData();
    form.append('title', title);
    form.append('case_id', caseId);
    tags.forEach((t) => form.append('tags', t));
    form.append('file', file);
    try {
      await uploadDocument(form).unwrap();
      setUploadMsg({ ok: true, text: 'Uploaded. It will be chunked and embedded shortly.' });
      setTitle('');
      setFile(null);
      setTags([]);
      formEl.reset();
    } catch (err) {
      setUploadMsg({ ok: false, text: 'Upload failed: ' + errorDetail(err, 'Unknown error') });
    }
  };

  // Search limited to this case
  const [searchCases, { data: result, isLoading: searching, error: searchError }] = useSearchCasesMutation();
  const [query, setQuery] = useState('');
  const onSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    await searchCases({ query, case_id: caseId, top_k: 5 });
  };

  const back = (
    <Link to="/dashboard" className="link" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem', marginBottom: '1rem' }}>
      <ArrowLeft size={16} aria-hidden="true" /> Back to dashboard
    </Link>
  );

  if (isLoading) {
    return <div className="page-wrap" style={{ maxWidth: '1200px' }}><p role="status" className="muted">Loading case...</p></div>;
  }
  if (isError || !data) {
    const notFound = (error as { status?: number } | undefined)?.status === 404;
    return (
      <div className="page-wrap" style={{ maxWidth: '1200px' }}>
        {back}
        {notFound ? (
          <div role="alert" data-testid="case-not-found" className="card" style={{ padding: '2rem', textAlign: 'center' }}>
            <h1 style={{ fontSize: '1.4rem' }}>Case not found</h1>
            <p className="muted" style={{ marginTop: '0.5rem' }}>There is no case with this ID in your account.</p>
          </div>
        ) : (
          <div role="alert" data-testid="case-error" className="alert-error" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1rem' }}>
            <span>Could not load this case.</span>
            <button type="button" className="btn-secondary" onClick={() => refetch()}>Retry</button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="page-wrap" style={{ maxWidth: '1200px' }}>
      {back}
      <div className="card page-header">
        <div style={{ minWidth: 0 }}>
          <h1 style={{ fontSize: '1.8rem', fontWeight: 700, overflowWrap: 'anywhere' }}>{data.case_id}</h1>
          <p className="muted" style={{ marginTop: '0.4rem' }}>
            {data.document_count} {data.document_count === 1 ? 'document' : 'documents'} · {data.chunk_count} {data.chunk_count === 1 ? 'chunk' : 'chunks'}
          </p>
        </div>
        <div className="status-chips" style={{ marginTop: 0 }}>
          {STATUS_ORDER.filter((s) => data.status_counts[s]).map((s) => (
            <StatusBadge key={s} status={s} count={data.status_counts[s]} />
          ))}
        </div>
      </div>

      <div className="case-layout">
        <section className="card" style={{ padding: '1.5rem' }} aria-labelledby="case-docs-heading">
          <h2 id="case-docs-heading" style={{ fontSize: '1.2rem', fontWeight: 600, marginBottom: '1rem' }}>Documents</h2>
          <div className="table-scroll" role="region" aria-label="Case documents table" tabIndex={0}>
            <table className="doc-table">
              <caption className="sr-only">Documents in this case</caption>
              <thead><tr><th scope="col">Title</th><th scope="col">Chunks</th><th scope="col">Status</th></tr></thead>
              <tbody>
                {data.documents.map((d) => (
                  <tr key={d.id}>
                    <td style={{ overflowWrap: 'anywhere' }}>
                      <span style={{ fontWeight: 500 }}>{d.title}</span>
                      {(d.source || (d.tags && d.tags.length > 0)) && (
                        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.4rem', marginTop: '0.35rem' }}>
                          <SourceBadge source={d.source} />
                          <TagChips tags={d.tags} />
                        </div>
                      )}
                      {d.status === 'failed' && d.failure_reason && (
                        <div style={{ color: 'var(--danger-text)', fontSize: '0.8rem', marginTop: '0.25rem' }}>{d.failure_reason}</div>
                      )}
                    </td>
                    <td>{d.chunk_count}</td>
                    <td><StatusBadge status={d.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.documents.some((d) => d.status === 'failed') && (
            <p style={{ marginTop: '0.75rem', fontSize: '0.85rem' }}>
              <Link to="/documents" className="link">Retry failed documents on the Documents page</Link>
            </p>
          )}
        </section>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', minWidth: 0 }}>
          <section className="card" style={{ padding: '1.5rem' }} aria-labelledby="case-upload-heading">
            <h2 id="case-upload-heading" style={{ fontSize: '1.2rem', fontWeight: 600, marginBottom: '1rem' }}>
              <Upload size={16} aria-hidden="true" /> Add a PDF to this case
            </h2>
            {uploadMsg && (
              <div role={uploadMsg.ok ? 'status' : 'alert'} className={uploadMsg.ok ? 'muted' : 'alert-error'} style={{ marginBottom: '0.75rem', color: uploadMsg.ok ? 'var(--success-text)' : undefined }}>
                {uploadMsg.text}
              </div>
            )}
            <form onSubmit={onUpload} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <label htmlFor="case-doc-title">Title</label>
              <input id="case-doc-title" className="input-field" required maxLength={512} value={title} onChange={(e) => setTitle(e.target.value)} />
              <label htmlFor="case-doc-file">PDF file</label>
              <input id="case-doc-file" className="input-field" type="file" accept="application/pdf,.pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <TagInput id="case-doc-tags" tags={tags} onChange={setTags} />
              <button type="submit" className="btn-primary" disabled={uploading} style={{ justifyContent: 'center' }}>
                {uploading ? 'Uploading...' : 'Upload'}
              </button>
            </form>
          </section>

          <section className="card" style={{ padding: '1.5rem' }} aria-labelledby="case-search-heading">
            <h2 id="case-search-heading" style={{ fontSize: '1.2rem', fontWeight: 600, marginBottom: '1rem' }}>
              <SearchIcon size={16} aria-hidden="true" /> Search this case
            </h2>
            <form onSubmit={onSearch} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <label htmlFor="case-query">Question</label>
              <input id="case-query" className="input-field" required value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask about the documents in this case" />
              <button type="submit" className="btn-primary" disabled={searching} style={{ justifyContent: 'center' }}>
                {searching ? 'Searching...' : 'Search case'}
              </button>
            </form>
            {searchError && (
              <div role="alert" className="alert-error" style={{ marginTop: '1rem' }}>
                {errorDetail(searchError, 'Search failed')}
              </div>
            )}
            {result && (
              <div data-testid="case-search-result" style={{ marginTop: '1rem' }}>
                <p style={{ lineHeight: 1.6, whiteSpace: 'pre-line' }}>{result.answer}</p>
                <ul style={{ listStyle: 'none', marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                  {result.hits.map((h, i) => (
                    <li key={h.chunk_id} className="card" style={{ padding: '0.9rem', background: 'var(--surface-inset)' }}>
                      <strong style={{ color: 'var(--link)' }}>[{i + 1}] {h.document_title}</strong>
                      <span className="muted" style={{ marginLeft: '0.5rem', fontSize: '0.8rem' }}>match {i + 1} of {result.hits.length}</span>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.4rem' }}>
                        <SourceBadge source={h.source} />
                        <TagChips tags={h.tags} />
                      </div>
                      <p style={{ fontSize: '0.9rem', marginTop: '0.4rem' }}>"{h.content}"</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
};
