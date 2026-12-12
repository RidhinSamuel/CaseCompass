import type { ExtractionReport } from '../api/apiSlice';

/** "page 4" / "pages 31–60" / "pages 2, 5–7 and 9": consecutive runs become ranges. */
export const formatPageList = (pages: number[]): string => {
  const sorted = [...pages].sort((a, b) => a - b);
  const runs: string[] = [];
  let start = sorted[0];
  let prev = sorted[0];
  for (const p of sorted.slice(1).concat(Number.NaN)) {
    if (p === prev + 1) {
      prev = p;
      continue;
    }
    runs.push(start === prev ? `${start}` : `${start}–${prev}`);
    start = p;
    prev = p;
  }
  const label = sorted.length === 1 ? 'page' : 'pages';
  const joined = runs.length > 1 ? `${runs.slice(0, -1).join(', ')} and ${runs[runs.length - 1]}` : runs[0];
  return `${label} ${joined}`;
};

/** Sentence describing pages that contributed no text, or null if every page was read. */
export const describeSkippedPages = (report: ExtractionReport): string | null => {
  const parts: string[] = [];
  if (report.scanned_pages.length) {
    parts.push(`${formatPageList(report.scanned_pages)} look scanned (images with no text layer)`);
  }
  if (report.blank_pages.length) {
    parts.push(`${formatPageList(report.blank_pages)} ${report.blank_pages.length === 1 ? 'is' : 'are'} blank`);
  }
  if (!parts.length) return null;
  const sentence = parts.join('; ');
  return sentence.charAt(0).toUpperCase() + sentence.slice(1) + '.';
};
