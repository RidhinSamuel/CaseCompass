// happy-dom reports `prefers-color-scheme: light` as matching. Tests expect a browser
// with no preference (so the theme default is dark); tests that need one override it.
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
