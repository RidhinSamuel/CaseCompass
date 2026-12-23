// True when the server could not be reached (network failure, timeout) or answered 5xx,
// as opposed to answering with a 4xx such as 401 for a wrong password.
export function isUnreachable(err: unknown): boolean {
  const e = err as { status?: unknown; originalStatus?: unknown } | null | undefined;
  // nginx answers 502/504 with an HTML page, which RTK Query reports as PARSING_ERROR + originalStatus.
  if (e?.status === 'PARSING_ERROR') return typeof e.originalStatus === 'number' && e.originalStatus >= 500;
  return e?.status === 'FETCH_ERROR' || e?.status === 'TIMEOUT_ERROR' || (typeof e?.status === 'number' && e.status >= 500);
}

export const UNREACHABLE_MESSAGE = 'Cannot reach the server, try again.';

// Turn an RTK Query / fetch error into a message safe to show the user.
// FastAPI sends `{"detail": "text"}`, or `{"detail": [{"msg": ...}]}` for 422
// validation errors. Anything else (network failure, unknown shape) uses the fallback.
export function errorDetail(err: unknown, fallback: string): string {
  const data = (err as { data?: { detail?: unknown } } | null | undefined)?.data;
  const detail = data?.detail;
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((d) => (d && typeof d === 'object' ? (d as { msg?: unknown }).msg : undefined))
      .filter((m): m is string => typeof m === 'string' && m.length > 0);
    if (msgs.length) return msgs.join('; ');
  }
  return fallback;
}
