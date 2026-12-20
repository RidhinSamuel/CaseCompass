#!/bin/bash
# Cloud environment setup script (paste into the environment's setup script field).
# graphify: knowledge-graph CLI + Claude Code skill (non-fatal if it fails)
if command -v uv >/dev/null 2>&1; then
  uv tool install graphifyy -q || true
  export PATH="$HOME/.local/bin:$PATH"
  command -v graphify >/dev/null 2>&1 && graphify install || true
fi
# caveman: npx launcher, pre-fetch it so first use is fast
if command -v npx >/dev/null 2>&1; then
  npx -y @caveman-ai/cli@latest --help >/dev/null 2>&1 || true
fi
exit 0
