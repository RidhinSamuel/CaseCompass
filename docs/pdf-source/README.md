# Source of `docs/CaseCompass_Project_Overview.pdf`

`overview.html` is rendered to PDF with Playwright's Chromium:

```bash
node docs/pdf-source/render.js "$PWD/docs/pdf-source/overview.html" docs/CaseCompass_Project_Overview.pdf
```

Image paths in the HTML are relative to the HTML file (`../screenshots/...`), so the repository can live anywhere.
