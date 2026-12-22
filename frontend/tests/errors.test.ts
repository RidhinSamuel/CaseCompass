import { describe, it, expect } from 'vitest';
import { errorDetail, isUnreachable } from '../src/utils/errors';

describe('errorDetail', () => {
  it('returns a string detail from the server', () => {
    expect(errorDetail({ status: 413, data: { detail: 'File too large (max 10 MB)' } }, 'x')).toBe(
      'File too large (max 10 MB)',
    );
  });
  it('joins FastAPI validation errors (422)', () => {
    const err = { status: 422, data: { detail: [{ msg: 'field required' }, { msg: 'too short' }] } };
    expect(errorDetail(err, 'x')).toBe('field required; too short');
  });
  it('falls back for network errors and unknown shapes', () => {
    expect(errorDetail({ status: 'FETCH_ERROR', error: 'boom' }, 'fallback')).toBe('fallback');
    expect(errorDetail(undefined, 'fallback')).toBe('fallback');
    expect(errorDetail({ data: { detail: 5 } }, 'fallback')).toBe('fallback');
  });
});

describe('isUnreachable', () => {
  it('is true for network errors, timeouts, 5xx and an HTML 5xx page (nginx 502)', () => {
    expect(isUnreachable({ status: 'FETCH_ERROR' })).toBe(true);
    expect(isUnreachable({ status: 'TIMEOUT_ERROR' })).toBe(true);
    expect(isUnreachable({ status: 503 })).toBe(true);
    expect(isUnreachable({ status: 'PARSING_ERROR', originalStatus: 502 })).toBe(true);
  });
  it('is false for 4xx answers, odd shapes and nothing', () => {
    expect(isUnreachable({ status: 401, data: {} })).toBe(false);
    expect(isUnreachable({ status: 422 })).toBe(false);
    expect(isUnreachable({ status: 'PARSING_ERROR', originalStatus: 200 })).toBe(false);
    expect(isUnreachable(null)).toBe(false);
    expect(isUnreachable(undefined)).toBe(false);
  });
});
