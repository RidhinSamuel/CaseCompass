import React, { useEffect, useState } from 'react';
import {
  useGetDocumentsQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  type ExtractionReport,
} from '../api/apiSlice';
import { Upload, FileText, Plus, RefreshCw, Trash2, RotateCcw, AlertTriangle } from 'lucide-react';
import { TagInput } from '../components/TagInput';
import { SourceBadge, TagChips } from '../components/DocMeta';
import { errorDetail } from '../utils/errors';
import { describeSkippedPages, formatPageList } from '../utils/extraction';

// How often the list is refetched while a document is still being processed.
export const POLL_INTERVAL_MS = 3000;

const MAX_FILE_BYTES = 10 * 1024 * 1024;

const formatSize = (bytes: number) =>
  bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;

export const Documents: React.FC = () => {
  // Poll only while some document is pending or processing; stop when all have settled.
  const [pollingInterval, setPollingInterval] = useState(0);
  const { data, isLoading, isError, refetch } = useGetDocumentsQuery(undefined, { pollingInterval });
  const documents = data ?? [];
  const hasActive = documents.some((d) => d.status === 'pending' || d.status === 'processing');
  useEffect(() => {
    setPollingInterval(hasActive ? POLL_INTERVAL_MS : 0);
  }, [hasActive]);
  const [createDocument, { isLoading: isCreating }] = useCreateDocumentMutation();
  const [uploadDocument, { isLoading: isUploading }] = useUploadDocumentMutation();
  const busy = isCreating || isUploading;
  const [deleteDocument] = useDeleteDocumentMutation();
  const [retryDocument] = useRetryDocumentMutation();
  // Id of the document whose Delete/Retry request is in flight.
  const [actionId, setActionId] = useState<string | null>(null);
  // Last Delete/Retry/Upload failure, shown inline (no browser alert).
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleDelete = async (id: string, docTitle: string) => {
    if (!window.confirm(`Delete "${docTitle}"? This also removes its search data and cannot be undone.`)) return;
    setActionId(id);
    setErrorMsg(null);
    try {
      await deleteDocument(id).unwrap();
    } catch (err) {
      setErrorMsg('Delete failed: ' + errorDetail(err, 'Unknown error'));
    } finally {
      setActionId(null);
    }
  };

  const handleRetry = async (id: string) => {
    setActionId(id);
    setErrorMsg(null);
    try {
      await retryDocument(id).unwrap();
    } catch (err) {
      setErrorMsg('Retry failed: ' + errorDetail(err, 'Unknown error'));
    } finally {
      setActionId(null);
    }
  };

  const [mode, setMode] = useState<'pdf' | 'text'>('pdf');
  const [title, setTitle] = useState('');
  const [caseId, setCaseId] = useState('');
  const [rawText, setRawText] = useState('');
  const [tags, setTags] = useState<string[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  // Set when an uploaded PDF had pages that could not be read.
  const [warningMsg, setWarningMsg] = useState<string | null>(null);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccessMsg(null);
    setWarningMsg(null);
    setErrorMsg(null);
    let report: ExtractionReport | null | undefined;
    try {
      if (mode === 'pdf') {
        if (!file) {
          setFileError('Please choose a PDF file.');
          return;
        }
        const formData = new FormData();
        formData.append('title', title);
        if (caseId) formData.append('case_id', caseId);
        tags.forEach((t) => formData.append('tags', t));
        formData.append('file', file);
        report = (await uploadDocument(formData).unwrap()).extraction;
        setFile(null);
        setFileError(null);
        const input = (e.target as HTMLFormElement).querySelector<HTMLInputElement>('input[type="file"]');
        if (input) input.value = '';
      } else {
        await createDocument({
          title,
          case_id: caseId || undefined,
          raw_text: rawText,
          tags: tags.length > 0 ? tags : undefined,
        }).unwrap();
        setRawText('');
      }
      setTitle('');
      setCaseId('');
      setTags([]);
      const skipped = report ? describeSkippedPages(report) : null;
      if (report && skipped) {
        setWarningMsg(
          `Uploaded, but text was read from only ${report.text_page_count} of ${report.page_count} pages. ` +
            `${skipped} Answers cannot come from those pages. Run OCR on the PDF and upload it again to include them.`,
        );
      } else {
        setSuccessMsg(
          report
            ? `Document uploaded: text read from all ${report.page_count} pages. It will be chunked and embedded shortly.`
            : 'Document uploaded! It will be chunked and embedded shortly.',
        );
      }
    } catch (err) {
      setErrorMsg('Upload failed: ' + errorDetail(err, 'Unknown error'));
    }
  };

  return (
    <div className="page-wrap" style={{ maxWidth: '1200px' }}>
      <div className="docs-grid">
        {/* Upload Form */}
        <div>
          <div className="glass-panel" style={{ padding: '2rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.5rem' }}>
              <div style={{ padding: '0.5rem', borderRadius: '8px', background: 'rgba(59, 130, 246, 0.15)' }}>
                <Upload size={20} color="#60a5fa" />
              </div>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 600 }}>Upload Case File</h2>
            </div>

            {errorMsg && (
              <div role="alert" style={{ background: 'rgba(239, 68, 68, 0.15)', border: '1px solid rgba(239, 68, 68, 0.3)', borderRadius: '8px', padding: '0.75rem 1rem', color: 'var(--danger-text)', fontSize: '0.85rem', marginBottom: '1.5rem' }}>
                {errorMsg}
              </div>
            )}

            {successMsg && (
              <div style={{ background: 'rgba(34, 197, 94, 0.15)', border: '1px solid rgba(34, 197, 94, 0.3)', borderRadius: '8px', padding: '0.75rem 1rem', color: 'var(--success-text)', fontSize: '0.85rem', marginBottom: '1.5rem' }}>
                {successMsg}
              </div>
            )}

            {warningMsg && (
              <div role="alert" style={{ display: 'flex', gap: '0.6rem', background: 'rgba(245, 158, 11, 0.12)', border: '1px solid rgba(245, 158, 11, 0.35)', borderRadius: '8px', padding: '0.75rem 1rem', color: 'var(--warn-text)', fontSize: '0.85rem', marginBottom: '1.5rem' }}>
                <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
                <span>{warningMsg}</span>
              </div>
            )}

            <form onSubmit={handleUpload} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div>
                <label htmlFor="doc-title" style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, marginBottom: '0.5rem', color: 'var(--text-muted)' }}>Document Title *</label>
                <input
                  id="doc-title"
                  type="text"
                  required
                  className="input-field"
                  placeholder="e.g. Supreme Court Judgement 2024 - Contract Dispute"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>

              <div>
                <label htmlFor="doc-case" style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, marginBottom: '0.5rem', color: 'var(--text-muted)' }}>Case ID / Reference (Optional)</label>
                <input
                  id="doc-case"
                  type="text"
                  className="input-field"
                  placeholder="e.g. CASE-2024-884"
                  value={caseId}
                  onChange={(e) => setCaseId(e.target.value)}
                />
              </div>

              <TagInput id="doc-tags" tags={tags} onChange={setTags} />

              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button
                  type="button"
                  onClick={() => setMode('pdf')}
                  className={mode === 'pdf' ? 'btn-primary' : 'btn-secondary'}
                  style={{ flex: 1, justifyContent: 'center', padding: '0.5rem', fontSize: '0.85rem' }}
                >
                  Upload PDF
                </button>
                <button
                  type="button"
                  onClick={() => setMode('text')}
                  className={mode === 'text' ? 'btn-primary' : 'btn-secondary'}
                  style={{ flex: 1, justifyContent: 'center', padding: '0.5rem', fontSize: '0.85rem' }}
                >
                  Paste text
                </button>
              </div>

              {mode === 'pdf' ? (
                <div>
                  <label htmlFor="doc-file" style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, marginBottom: '0.5rem', color: 'var(--text-muted)' }}>PDF File * (max 10 MB)</label>
                  <input
                    id="doc-file"
                    type="file"
                    accept="application/pdf,.pdf"
                    className="input-field"
                    onChange={(e) => {
                      setFileError(null);
                      const f = e.target.files?.[0] ?? null;
                      if (f && f.size > MAX_FILE_BYTES) {
                        setFile(null);
                        setFileError('File is too large (max 10 MB).');
                        return;
                      }
                      setFile(f);
                    }}
                  />
                  {file && (
                    <p style={{ marginTop: '0.5rem', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      {file.name} ({formatSize(file.size)})
                    </p>
                  )}
                  {fileError && (
                    <p style={{ marginTop: '0.5rem', fontSize: '0.8rem', color: 'var(--danger-text)' }}>{fileError}</p>
                  )}
                </div>
              ) : (
                <div>
                  <label htmlFor="doc-text" style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, marginBottom: '0.5rem', color: 'var(--text-muted)' }}>Case Text Content *</label>
                  <textarea
                    id="doc-text"
                    required
                    rows={8}
                    className="input-field"
                    placeholder="Paste legal document text, judgement, petition, or contract clauses here..."
                    value={rawText}
                    onChange={(e) => setRawText(e.target.value)}
                    style={{ fontFamily: 'inherit', resize: 'vertical' }}
                  />
                </div>
              )}

              <button type="submit" disabled={busy} className="btn-primary" style={{ justifyContent: 'center', padding: '0.8rem' }}>
                {busy ? 'Publishing Ingestion Job...' : <><Plus size={18} /> Queue Ingestion Job</>}
              </button>
            </form>
          </div>
        </div>

        {/* Documents List */}
        <div>
          <div className="glass-panel" style={{ padding: '2rem' }}>
            <div className="docs-list-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <FileText size={20} color="#c084fc" />
                <h2 style={{ fontSize: '1.25rem', fontWeight: 600 }}>Your Documents ({documents.length})</h2>
              </div>
              <button onClick={() => refetch()} className="btn-secondary" style={{ padding: '0.4rem 0.75rem', fontSize: '0.8rem' }}>
                <RefreshCw size={14} /> Refresh Status
              </button>
            </div>

            {isLoading ? (
              <p style={{ color: 'var(--text-muted)' }}>Loading documents...</p>
            ) : isError && data === undefined ? (
              <div role="alert" data-testid="documents-error" style={{ textAlign: 'center', padding: '3rem 1rem', color: 'var(--danger-text)' }}>
                <p>Could not load your documents. Please try again.</p>
                <button type="button" className="btn-secondary" onClick={() => refetch()}>Retry</button>
              </div>
            ) : documents.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '3rem 1rem', color: 'var(--text-muted)' }}>
                <FileText size={40} style={{ marginBottom: '0.75rem', opacity: 0.5 }} />
                <p>No documents uploaded yet. Use the form on the left to add legal documents.</p>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {documents.map((doc) => (
                  <div key={doc.id} className="glass-panel" style={{ padding: '1.25rem', borderRadius: '10px' }}>
                    <div className="doc-card-head">
                      <div style={{ minWidth: 0, overflowWrap: 'anywhere' }}>
                        <h4 style={{ fontSize: '1rem', fontWeight: 600, marginBottom: '0.25rem' }}>{doc.title}</h4>
                        {doc.source_filename && (
                          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>{doc.source_filename}</p>
                        )}
                        {doc.case_id && (
                          <span style={{ fontSize: '0.8rem', color: 'var(--link)', background: 'rgba(59, 130, 246, 0.15)', padding: '0.1rem 0.5rem', borderRadius: '4px', display: 'inline-block', marginBottom: '0.5rem' }}>
                            Case: {doc.case_id}
                          </span>
                        )}
                      </div>
                      <span className={`badge ${doc.status === 'ready' ? 'badge-green' : doc.status === 'failed' ? 'badge-amber' : 'badge-blue'}`}>
                        {doc.status}
                      </span>
                    </div>
                    {(doc.source || (doc.tags && doc.tags.length > 0)) && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem', marginTop: '0.5rem' }}>
                        <SourceBadge source={doc.source} />
                        <TagChips tags={doc.tags} />
                      </div>
                    )}

                    {doc.status === 'failed' && doc.failure_reason && (
                      <p data-testid="failure-reason" style={{ display: 'flex', gap: '0.4rem', marginTop: '0.6rem', fontSize: '0.8rem', color: 'var(--danger-text)' }}>
                        <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
                        <span>{doc.failure_reason}</span>
                      </p>
                    )}
                    {doc.extraction && describeSkippedPages(doc.extraction) && (
                      <p style={{ display: 'flex', gap: '0.4rem', marginTop: '0.6rem', fontSize: '0.8rem', color: 'var(--warn-text)' }}>
                        <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
                        <span>{describeSkippedPages(doc.extraction)} Not searchable.</span>
                      </p>
                    )}
                    {doc.extraction && doc.extraction.pages_with_unread_images.length > 0 && (
                      <p style={{ marginTop: '0.4rem', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        Images on {formatPageList(doc.extraction.pages_with_unread_images)} were not read (their text, if any, is not searchable).
                      </p>
                    )}

                    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '1.5rem', marginTop: '0.75rem', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      <span>Chunks: <strong style={{ color: 'var(--text-strong)' }}>{doc.chunk_count}</strong></span>
                      {doc.extraction && (
                        <span>
                          Pages read:{' '}
                          <strong style={{ color: doc.extraction.text_page_count < doc.extraction.page_count ? 'var(--warn-text)' : 'var(--text-strong)' }}>
                            {doc.extraction.text_page_count} / {doc.extraction.page_count}
                          </strong>
                        </span>
                      )}
                      <span>Created: {new Date(doc.created_at).toLocaleDateString()}</span>
                      <div style={{ display: 'flex', gap: '0.5rem', marginLeft: 'auto' }}>
                        {doc.status === 'failed' && (
                          <button
                            type="button"
                            onClick={() => handleRetry(doc.id)}
                            disabled={actionId === doc.id}
                            className="btn-secondary"
                            style={{ padding: '0.3rem 0.6rem', fontSize: '0.75rem' }}
                          >
                            <RotateCcw size={13} /> Retry
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDelete(doc.id, doc.title)}
                          disabled={actionId === doc.id}
                          className="btn-secondary"
                          style={{ padding: '0.3rem 0.6rem', fontSize: '0.75rem', color: 'var(--danger-text)' }}
                          aria-label={`Delete ${doc.title}`}
                        >
                          <Trash2 size={13} /> Delete
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
