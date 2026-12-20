import React from 'react';

// One colour per ingestion status; unknown statuses fall back to blue.
const CLASS: Record<string, string> = {
  ready: 'badge-green',
  failed: 'badge-red',
  pending: 'badge-blue',
  processing: 'badge-blue',
};

export const StatusBadge: React.FC<{ status: string; count?: number }> = ({ status, count }) => (
  <span className={`badge ${CLASS[status] ?? 'badge-blue'}`}>
    {count === undefined ? status : `${count} ${status}`}
  </span>
);
