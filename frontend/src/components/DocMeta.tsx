import React from 'react';
import { SOURCE_LABEL } from '../utils/tags';

// How a document or hit arrived (PDF upload or pasted text) and its tags.
export const SourceBadge: React.FC<{ source?: string | null }> = ({ source }) =>
  source ? <span className="badge badge-source" data-testid="source-badge">{SOURCE_LABEL[source] ?? source}</span> : null;

export const TagChips: React.FC<{ tags?: string[] | null }> = ({ tags }) =>
  tags && tags.length > 0 ? (
    <ul aria-label="Tags" className="tag-list">
      {tags.map((t) => (
        <li key={t} className="tag-chip">{t}</li>
      ))}
    </ul>
  ) : null;
