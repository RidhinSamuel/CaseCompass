import React, { useState } from 'react';
import { useSearchCasesMutation, useGetDocumentsQuery } from '../api/apiSlice';
import { errorDetail } from '../utils/errors';
import { SourceBadge, TagChips } from '../components/DocMeta';
import { Search as SearchIcon, Bot, BookOpen, Filter, Sparkles } from 'lucide-react';

/** Option label: a long id keeps its start and its end (first 20, ellipsis, last 17), so two ids with
 *  the same first 40 characters stay distinguishable; the full id is in `value` and `title` (T-R2-5). */
function caseLabel(id: string): string {
  return id.length > 40 ? `${id.slice(0, 20)}…${id.slice(-17)}` : id
}

/** Short stable tag of an id (first 4 hex digits of its FNV-1a hash). */
function idTag(id: string): string {
  let h = 0x811c9dc5
  for (let i = 0; i < id.length; i++) {
    h ^= id.charCodeAt(i)
    h = Math.imul(h, 0x01000193) >>> 0
  }
  return h.toString(16).padStart(8, '0').slice(0, 4)
}

/** Labels for the case filter. Two ids whose shortened labels are equal (they differ only in the
 *  middle) get ` #<tag>` appended, so every option is unambiguous (T-R3-4). */
function caseLabels(ids: string[]): Map<string, string> {
  const base = ids.map((id) => [id, caseLabel(id)] as const)
  const count = new Map<string, number>()
  base.forEach(([, l]) => count.set(l, (count.get(l) ?? 0) + 1))
  return new Map(base.map(([id, l]) => [id, (count.get(l) ?? 0) > 1 ? `${l} #${idTag(id)}` : l]))
}

export const Search: React.FC = () => {
  const [query, setQuery] = useState('');
  const [selectedCaseId, setSelectedCaseId] = useState('');
  const [topK, setTopK] = useState(5);

  const { data: documents = [] } = useGetDocumentsQuery();
  const [searchCases, { data: searchResult, isLoading, error }] = useSearchCasesMutation();

  const caseIds = Array.from(new Set(documents.map((d) => d.case_id).filter(Boolean)));
  const labels = caseLabels(caseIds as string[]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    await searchCases({
      query,
      case_id: selectedCaseId || undefined,
      top_k: Number(topK),
    });
  };

  return (
    <div className="page-wrap" style={{ maxWidth: '1100px' }}>
      {/* Header */}
      <header className="page-title">
        <p className="eyebrow"><Sparkles size={14} aria-hidden="true" /> Search</p>
        <h1 className="search-title">AI Judicial Research Assistant</h1>
        <p className="muted lede">
          Perform hybrid vector + keyword search over your user-isolated legal documents and synthesize cited answers.
        </p>
      </header>

      {/* Search Input Box */}
      <div className="card search-card">
        <form onSubmit={handleSearch}>
          <div className="search-row">
            <div className="input-icon">
              <input
                type="text"
                required
                className="input-field"
                placeholder="Ask a legal question (e.g. What are the requirements for breach of contract remedies?)"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                style={{ paddingLeft: '2.75rem', fontSize: '1.05rem', padding: '0.85rem 1rem 0.85rem 2.75rem' }}
              />
              <SearchIcon size={20} aria-hidden="true" />
            </div>
            <button type="submit" disabled={isLoading} className="btn-primary" style={{ padding: '0 1.75rem', fontSize: '1rem' }}>
              {isLoading ? 'Searching...' : 'Run Search'}
            </button>
          </div>

          <div className="search-options">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Filter size={14} />
              <label htmlFor="case-filter">Filter Case ID:</label>
              <select
                id="case-filter"
                className="input-field"
                value={selectedCaseId}
                onChange={(e) => setSelectedCaseId(e.target.value)}
                style={{ padding: '0.35rem 0.75rem', fontSize: '0.85rem', width: 'auto' }}
              >
                <option value="">All My Cases</option>
                {caseIds.map((cid) => (
                  <option key={cid} value={cid!} title={cid!}>{labels.get(cid!)}</option>
                ))}
              </select>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <label htmlFor="top-k">Top K Chunks:</label>
              <select
                id="top-k"
                className="input-field"
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                style={{ padding: '0.35rem 0.75rem', fontSize: '0.85rem', width: 'auto' }}
              >
                <option value={3}>3</option>
                <option value={5}>5</option>
                <option value={10}>10</option>
              </select>
            </div>
          </div>
        </form>
      </div>

      {/* Error state */}
      {error && (
        <div role="alert" className="alert-error" style={{ marginBottom: '2rem' }}>
          {errorDetail(error, 'Failed to connect to backend RAG pipeline')}
        </div>
      )}

      {/* Results View */}
      {searchResult && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
          {/* Generated Answer Card */}
          <div className="card answer-card">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
              <div className="icon-tile">
                <Bot size={22} />
              </div>
              <h2 className="eyebrow" style={{ margin: 0 }}>Synthesized RAG Answer</h2>
            </div>
            <p style={{ lineHeight: 1.7, fontSize: '1.05rem', color: 'var(--text-main)', whiteSpace: 'pre-line' }}>
              {searchResult.answer}
            </p>
          </div>

          {/* Retrieved Chunks Card */}
          <div className="card" style={{ padding: '2rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.5rem' }}>
              <BookOpen size={20} />
              <h3 style={{ fontSize: '1.15rem', fontWeight: 600 }}>Retrieved Context Chunks ({searchResult.hits.length})</h3>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              {searchResult.hits.map((hit, idx) => (
                <div key={hit.chunk_id} className="card" style={{ padding: '1.25rem', background: 'var(--surface-inset)', borderRadius: '8px' }}>
                  <div className="hit-header">
                    <span style={{ fontWeight: 600, color: 'var(--link)' }}>
                      [{idx + 1}] {hit.document_title}
                    </span>
                    <span
                      className="badge badge-blue"
                      title={`Vector rank: ${hit.vector_rank ?? '-'} · BM25 rank: ${hit.bm25_rank ?? '-'}`}
                    >
                      Match {idx + 1} of {searchResult.hits.length}
                    </span>
                  </div>
                  {(hit.source || (hit.tags && hit.tags.length > 0)) && (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.6rem' }}>
                      <SourceBadge source={hit.source} />
                      <TagChips tags={hit.tags} />
                    </div>
                  )}
                  <p style={{ fontSize: '0.92rem', color: 'var(--text-main)', lineHeight: 1.5, background: 'var(--surface-inset)', padding: '0.75rem', borderRadius: '6px' }}>
                    "{hit.content}"
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
