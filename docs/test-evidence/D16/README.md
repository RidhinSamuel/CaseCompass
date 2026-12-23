# D16 evidence

Setup: `npx vite --port 5197` in `frontend/`, Chromium (Playwright) at 320 x 800. `/api/` requests answered by route stubs: `GET /api/auth/me`, `GET /api/documents` (two documents whose case ids differ only in `Order-av` / `Order-dv`), and `POST /api/documents` answering `422` with the message the real schema produces for `raw_text` of control characters (taken from `DocumentCreate`). No backend ran, so this shows the rendering only.

1. T-R4-1: open `/documents`, type a title, choose "Paste text", type `\x01\x02\x03`, click "Queue Ingestion Job". Result: "Upload failed: Value error, raw_text must contain visible text, not only whitespace or invisible characters" is shown, no horizontal overflow. Screenshot `T-R4-1-paste-control-chars-error-320.jpg`.
2. T-R4-4: open `/search`, read the case filter. Result: `Writ-Petition-Civil-…nal-Hearing-Notes #1` and `... #2` (the pair that collided as `#3662` before), no horizontal overflow. Screenshot `T-R4-4-search-320-numbered-labels.jpg` (dropdown closed; labels read from the DOM).
