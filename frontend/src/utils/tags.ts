// Tag rules shared with the API (backend/app/core/text_safety.py::clean_tags): trim, collapse
// spaces, case-fold, drop blanks and duplicates; at most 10 tags of 40 characters each.
export const MAX_TAGS = 10;
export const MAX_TAG_LENGTH = 40;

export const normaliseTag = (raw: string): string =>
  raw.normalize('NFKC').split(/\s+/).filter(Boolean).join(' ').toLowerCase();

export type AddTagResult = { tags: string[]; error: string | null };

// Add one typed tag to the list; the error text is shown to the user and the list is unchanged.
export function addTag(tags: string[], raw: string): AddTagResult {
  const tag = normaliseTag(raw);
  if (!tag) return { tags, error: null };
  if (tags.includes(tag)) return { tags, error: null };
  if (tag.length > MAX_TAG_LENGTH) {
    return { tags, error: `A tag can have at most ${MAX_TAG_LENGTH} characters.` };
  }
  if (tags.length >= MAX_TAGS) {
    return { tags, error: `At most ${MAX_TAGS} tags are allowed.` };
  }
  return { tags: [...tags, tag], error: null };
}

export const SOURCE_LABEL: Record<string, string> = {
  upload: 'PDF upload',
  paste: 'Pasted text',
};
