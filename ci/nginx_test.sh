#!/usr/bin/env bash
# Container test for the frontend image's nginx config (CC-102).
# Usage: ci/nginx_test.sh <image>   (the image is run standalone; /api is not exercised)
set -euo pipefail
IMAGE="${1:?image}"
NAME=cc-nginx-test
docker rm -f "$NAME" >/dev/null 2>&1 || true
# `backend` is a header-echo server on the host (ci/header_echo.py), so the test can see what
# nginx sends upstream; nginx also refuses to start if the `backend` upstream does not resolve.
python3 "$(dirname "$0")/header_echo.py" 8000 &
ECHO_PID=$!
docker run -d --name "$NAME" --add-host backend:host-gateway -p 8081:80 "$IMAGE" >/dev/null
trap 'docker rm -f "$NAME" >/dev/null 2>&1 || true; kill "$ECHO_PID" 2>/dev/null || true' EXIT
for _ in $(seq 1 20); do curl -fsS http://localhost:8081/healthz >/dev/null 2>&1 && break; sleep 1; done
curl -fsS http://localhost:8081/healthz >/dev/null || { docker logs "$NAME"; exit 1; }

fail=0
check() { if ! "$@"; then echo "FAIL: $*"; fail=1; fi; }

# The security headers, checked on every response below: the three static ones, the CSP
# (CC-053 criterion 4) and no HSTS (this nginx serves plain HTTP).
sec_headers() {
  check grep -qi "^Content-Security-Policy: default-src 'self'" <<<"$1"
  check grep -qi "frame-ancestors 'none'" <<<"$1"
  check test -z "$(grep -i '^Strict-Transport-Security' <<<"$1" || true)"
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

# HSTS only when a TLS-terminating proxy says the request came in over HTTPS, on every block.
for path in / /some/unknown/route "$ASSET"; do
  H=$(curl -sI -H 'X-Forwarded-Proto: https' "http://localhost:8081$path")
  check grep -qi '^Strict-Transport-Security: max-age=31536000; includeSubDomains' <<<"$H"
  H=$(curl -sI -H 'X-Forwarded-Proto: http' "http://localhost:8081$path")
  check test -z "$(grep -i '^Strict-Transport-Security' <<<"$H" || true)"
done

# T-D3-3: the API sends its own security headers; nginx hides them on /api/ so the client gets
# exactly one of each (nginx's own), and the API's Cache-Control: no-store still reaches it.
for _ in $(seq 1 20); do curl -fsS http://localhost:8000/ >/dev/null 2>&1 && break; sleep 0.5; done
AP=$(curl -si -H 'X-Test-Backend-Headers: 1' http://localhost:8081/api/auth/me | tr -d '\r')
for h in Content-Security-Policy Referrer-Policy X-Frame-Options X-Content-Type-Options; do
  check test "$(grep -ci "^$h:" <<<"$AP")" = 1
done
check test "$(grep -ci '^Strict-Transport-Security:' <<<"$AP")" = 0
check grep -qi "^Content-Security-Policy: default-src 'self'" <<<"$AP"
check grep -qi '^Referrer-Policy: strict-origin-when-cross-origin' <<<"$AP"
check grep -qi '^Cache-Control: no-store' <<<"$AP"

# T-D3-5: a redirect keeps no scheme or host (behind a TLS proxy it must not downgrade to http://).
LOC=$(curl -sI http://localhost:8081/assets | tr -d '\r' | grep -i '^Location:' || true)
echo "GET /assets -> $LOC"
check test -n "$LOC"
check test -z "$(grep -i 'location: *http' <<<"$LOC" || true)"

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

# CC-104: the backend's /metrics is never reachable through nginx (explicit 404, not the SPA
# page), also under /api/ where requests would be proxied to the backend.
CODE=$(curl -s -o /tmp/metrics.out -w '%{http_code}' http://localhost:8081/metrics)
check test "$CODE" = 404
check test -z "$(grep -i 'casecompass_' /tmp/metrics.out || true)"
check test -z "$(grep -i '<div id="root"' /tmp/metrics.out || true)"
SEEN=$(curl -s http://localhost:8081/api/metrics)   # the header-echo stub answers; the point is
check test -z "$(grep -i 'casecompass_http' <<<"$SEEN" || true)"   # that no metrics text leaks

# T-A3-12: nginx must replace the client's own X-Forwarded-For, not append to it, so the API
# (which trusts only this proxy) can never take a client-written address as the client IP.
for _ in $(seq 1 20); do curl -fsS http://localhost:8000/ >/dev/null 2>&1 && break; sleep 0.5; done
FORGED=203.0.113.99
SEEN=$(curl -s -H "X-Forwarded-For: $FORGED, 198.51.100.1" -H "X-Real-IP: $FORGED" http://localhost:8081/api/echo)
echo "upstream saw: $SEEN"
XFF=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("x-forwarded-for", ""))' <<<"$SEEN")
REAL=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("x-real-ip", ""))' <<<"$SEEN")
check test -n "$XFF"
check test "${XFF#*$FORGED}" = "$XFF"         # the forged address is gone
check test "${XFF#*,}" = "$XFF"               # a single address, nothing appended
check test "$XFF" = "$REAL"                   # the one address is nginx's own view of the peer

exit $fail
