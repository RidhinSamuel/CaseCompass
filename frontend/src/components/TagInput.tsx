import React, { useId, useState } from 'react';
import { X } from 'lucide-react';
import { addTag, MAX_TAGS, MAX_TAG_LENGTH } from '../utils/tags';

interface Props {
  tags: string[];
  onChange: (tags: string[]) => void;
  label?: string;
  id?: string;
}

// Free-label input: type a tag and press Enter or comma (or leave the field) to add it, press
// Backspace in the empty field or the x button to remove one. Enter never submits the form.
export const TagInput: React.FC<Props> = ({ tags, onChange, label = 'Tags (optional)', id }) => {
  const auto = useId();
  const inputId = id ?? `tags-${auto}`;
  const hintId = `${inputId}-hint`;
  const errorId = `${inputId}-error`;
  const [draft, setDraft] = useState('');
  const [error, setError] = useState<string | null>(null);

  const commit = (raw: string) => {
    const res = addTag(tags, raw);
    setError(res.error);
    if (res.error === null) {
      setDraft('');
      if (res.tags !== tags) onChange(res.tags);
    }
  };

  // Pasted text such as "lease, appeal, roof" becomes one tag per comma or line.
  const onPaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    const text = e.clipboardData.getData('text');
    if (!/[,\n\r]/.test(text)) return;
    e.preventDefault();
    let next = tags;
    let err: string | null = null;
    for (const part of `${draft}${text}`.split(/[,\n\r]+/)) {
      const res = addTag(next, part);
      next = res.tags;
      if (res.error) err = res.error;
    }
    setError(err);
    setDraft('');
    if (next !== tags) onChange(next);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      commit(draft);
    } else if (e.key === 'Backspace' && draft === '' && tags.length > 0) {
      onChange(tags.slice(0, -1));
    }
  };

  return (
    <div>
      <label htmlFor={inputId} style={{ display: 'block', fontSize: '0.85rem', fontWeight: 500, marginBottom: '0.5rem', color: 'var(--text-muted)' }}>
        {label}
      </label>
      {tags.length > 0 && (
        <ul aria-label="Selected tags" className="tag-list" style={{ marginBottom: '0.5rem' }}>
          {tags.map((t) => (
            <li key={t} className="tag-chip">
              {t}
              <button
                type="button"
                className="tag-remove"
                aria-label={`Remove tag ${t}`}
                onClick={() => onChange(tags.filter((x) => x !== t))}
              >
                <X size={12} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <input
        id={inputId}
        type="text"
        className="input-field"
        value={draft}
        maxLength={MAX_TAG_LENGTH + 10}
        placeholder="e.g. lease, appeal"
        aria-describedby={error ? `${hintId} ${errorId}` : hintId}
        aria-invalid={error ? true : undefined}
        onChange={(e) => {
          setDraft(e.target.value);
          if (error) setError(null);
        }}
        onKeyDown={onKeyDown}
        onPaste={onPaste}
        onBlur={() => draft.trim() && commit(draft)}
      />
      <p id={hintId} style={{ marginTop: '0.4rem', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
        Press Enter or comma to add. Up to {MAX_TAGS} tags; tags are lower-cased.
      </p>
      {error && (
        <p id={errorId} role="alert" style={{ marginTop: '0.25rem', fontSize: '0.8rem', color: 'var(--danger-text)' }}>
          {error}
        </p>
      )}
    </div>
  );
};
