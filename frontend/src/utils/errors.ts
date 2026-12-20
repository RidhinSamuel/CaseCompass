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
