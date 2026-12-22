// happy-dom reports `prefers-color-scheme: light` as matching. Tests expect a browser
// with no preference; the theme default is light regardless (see themeSlice.initialTheme).
window.matchMedia = ((query: string) => ({
  matches: false,
  media: query,
  onchange: null,
  addEventListener: () => undefined,
  removeEventListener: () => undefined,
  addListener: () => undefined,
  removeListener: () => undefined,
  dispatchEvent: () => false,
})) as typeof window.matchMedia;
