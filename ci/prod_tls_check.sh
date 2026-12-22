#!/usr/bin/env bash
# Checks against a running docker-compose.prod.yml stack on https://localhost (self-signed
# certificate from scripts/make_dev_cert.sh). CERT is the certificate file to trust.
# Usage: CERT=certs/live/localhost/fullchain.pem ci/prod_tls_check.sh
set -euo pipefail
CERT="${CERT:?path to the self-signed fullchain.pem}"
H="${HTTPS_URL:-https://localhost}"
P="${HTTP_URL:-http://localhost}"
fail=0
check() { if ! "$@"; then echo "FAIL: $*"; fail=1; fi; }
export CURL_CA_BUNDLE="$CERT"

HDR=$(curl -sS -D- -o /dev/null "$H/")
echo "$HDR" | head -20
check grep -qi '^HTTP/[0-9.]* 200' <<<"$HDR"
check grep -qi '^strict-transport-security: max-age=31536000; includeSubDomains' <<<"$HDR"
check grep -qi "^content-security-policy: default-src 'self'" <<<"$HDR"
check grep -qi '^x-frame-options: DENY' <<<"$HDR"
check test "$(grep -ci '^strict-transport-security' <<<"$HDR")" = 1

# Plain HTTP: redirect to HTTPS (target is the configured domain), no HSTS over HTTP.
RED=$(curl -sS -D- -o /dev/null "$P/some/path?q=1")
check grep -qi '^HTTP/1.1 308' <<<"$RED"
check grep -qi '^location: https://.*/some/path?q=1' <<<"$RED"
check test -z "$(grep -i '^strict-transport-security' <<<"$RED" || true)"
# ACME http-01 path is served from the webroot, not redirected (404 when no challenge file).
check test "$(curl -s -o /dev/null -w '%{http_code}' "$P/.well-known/acme-challenge/none")" = 404
# A fake Host header must not steer the redirect.
check grep -qi 'location: https://localhost/' <(curl -sS -D- -o /dev/null -H 'Host: evil.example' "$P/")

# Unknown names are refused: a forged Host is not forwarded (421), an IP request (no SNI) fails the handshake.
check test "$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: evil.example' "$H/api/documents/")" = 421
if curl -sk -o /dev/null --max-time 5 "https://127.0.0.1/"; then echo "FAIL: served a request by IP"; fail=1; fi

# TLS versions: 1.2 and 1.3 work, 1.1 does not.
check test "$(curl -sS --tlsv1.2 --tls-max 1.2 -o /dev/null -w '%{http_code}' "$H/")" = 200
check test "$(curl -sS --tlsv1.3 -o /dev/null -w '%{http_code}' "$H/")" = 200
if curl -sS --tlsv1.1 --tls-max 1.1 -o /dev/null "$H/" 2>/dev/null; then echo "FAIL: TLS 1.1 accepted"; fail=1; fi

# /metrics is never served by nginx; the API port is not published on the host.
check test "$(curl -s -o /dev/null -w '%{http_code}' "$H/metrics")" = 404
check test "$(curl -s -o /dev/null -w '%{http_code}' "$H/api/metrics")" = 404
for port in 8000 5432 6379 5672 15672 9101; do
  if curl -s -o /dev/null --max-time 2 "http://localhost:$port/"; then echo "FAIL: port $port answers on the host"; fail=1; fi
done

# Secure cookies behind TLS.
EMAIL="tls-$(date +%s)@example.com"
curl -fsS -o /dev/null -X POST "$H/api/auth/register" -H "Origin: $H" -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"correct-horse-battery\",\"full_name\":\"TLS\"}"
LOGIN=$(curl -sS -D- -o /dev/null -X POST "$H/api/auth/login" -H "Origin: $H" \
  --data-urlencode "username=$EMAIL" --data-urlencode "password=correct-horse-battery")
check test "$(grep -ci '^set-cookie: cc_.*; Secure' <<<"$LOGIN")" = 2
check test "$(grep -ci '^set-cookie: cc_.*HttpOnly' <<<"$LOGIN")" = 2

[ "$fail" = 0 ] && echo "PROD TLS CHECKS OK"
exit "$fail"
