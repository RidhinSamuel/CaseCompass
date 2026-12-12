import { describe, expect, it } from 'vitest';
import { describeSkippedPages, formatPageList } from '../src/utils/extraction';

const report = (overrides = {}) => ({
  page_count: 60,
  text_page_count: 60,
  scanned_pages: [],
  blank_pages: [],
  pages_with_unread_images: [],
  ...overrides,
});

describe('formatPageList', () => {
  it('collapses consecutive pages into ranges', () => {
    expect(formatPageList([31, 32, 33])).toBe('pages 31–33');
    expect(formatPageList([9, 2, 5, 6, 7])).toBe('pages 2, 5–7 and 9');
    expect(formatPageList([4])).toBe('page 4');
  });
});

describe('describeSkippedPages', () => {
  it('returns null when every page was read', () => {
    expect(describeSkippedPages(report())).toBeNull();
  });

  it('describes scanned and blank pages', () => {
    const pages = Array.from({ length: 30 }, (_, i) => i + 31);
    expect(describeSkippedPages(report({ text_page_count: 29, scanned_pages: pages, blank_pages: [12] }))).toBe(
      'Pages 31–60 look scanned (images with no text layer); page 12 is blank.',
    );
  });
});
