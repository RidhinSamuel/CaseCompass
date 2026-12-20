#!/usr/bin/env bash
# Container test for the frontend image's nginx config (CC-102).
# Usage: ci/nginx_test.sh <image>   (the image is run standalone; /api is not exercised)
set -euo pipefail
IMAGE="${1:?image}"
NAME=cc-nginx-test
docker rm -f "$NAME" >/dev/null 2>&1 || true
# nginx refuses to start if the `backend` upstream does not resolve; point it at loopback.
docker run -d --name "$NAME" --add-host backend:127.0.0.1 -p 8081:80 "$IMAGE" >/dev/null
trap 'docker rm -f "$NAME" >/dev/null 2>&1 || true' EXIT
for _ in $(seq 1 20); do curl -fsS http://localhost:8081/healthz >/dev/null 2>&1 && break; sleep 1; done
curl -fsS http://localhost:8081/healthz >/dev/null || { docker logs "$NAME"; exit 1; }

fail=0
check() { if ! "$@"; then echo "FAIL: $*"; fail=1; fi; }

# The three security headers, checked on every response below.
sec_headers() {
  check grep -qi '^X-Content-Type-Options: nosniff' <<<"$1"
  check grep -qi '^X-Frame-Options: DENY' <<<"$1"
  check grep -qi '^Referrer-Policy: strict-origin-when-cross-origin' <<<"$1"
}

HEADERS=$(curl -sI http://localhost:8081/)
echo "$HEADERS"
sec_headers "$HEADERS"
# server_tokens off: no version in the Server header
check test -z "$(grep -i '^Server: nginx/' <<<"$HEADERS" || true)"

# Headers must also be present on the blocks that set their own add_header (SPA fallback and assets).
ASSET=$(grep -o '/assets/[^"]*\.js' <(curl -s http://localhost:8081/) | head -1)
AH=$(curl -sI "http://localhost:8081$ASSET")
check test -n "$ASSET"
sec_headers "$AH"
check grep -qi '^Cache-Control: public, immutable' <<<"$AH"

# Unknown path returns the SPA shell with 200.
CODE=$(curl -s -o /tmp/spa.html -w '%{http_code}' http://localhost:8081/some/unknown/route)
check test "$CODE" = 200
check grep -q '<div id="root"' /tmp/spa.html
sec_headers "$(curl -sI http://localhost:8081/some/unknown/route)"

# Body over 10 MB is rejected by nginx before it reaches the backend.
head -c 11534336 /dev/zero > /tmp/big.bin
CODE=$(curl -s -o /dev/null -w '%{http_code}' -X POST --data-binary @/tmp/big.bin http://localhost:8081/api/documents/upload)
echo "11 MB upload -> $CODE"
check test "$CODE" = 413

exit $fail
