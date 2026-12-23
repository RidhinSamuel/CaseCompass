#!/usr/bin/env bash
# Self-signed certificate for LOCAL or CI testing of docker-compose.prod.yml (CC-103).
# Not for real use: browsers do not trust it. For a real domain use the certbot path in docs/deployment.md ("Production with HTTPS")
# section 12 (scripts/tls_bootstrap.sh).
#
#   scripts/make_dev_cert.sh [DOMAIN] [CERTS_DIR]     defaults: localhost, ./certs
#
# Writes CERTS_DIR/live/DOMAIN/fullchain.pem and privkey.pem (the layout certbot uses), valid
# 30 days, with DOMAIN and localhost/127.0.0.1 as subject alternative names.
set -euo pipefail
DOMAIN="${1:-localhost}"
OUT="${2:-./certs}/live/$DOMAIN"
mkdir -p "$OUT"
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -sha256 \
  -keyout "$OUT/privkey.pem" -out "$OUT/fullchain.pem" \
  -subj "/CN=$DOMAIN" \
  -addext "subjectAltName=DNS:$DOMAIN,DNS:localhost,IP:127.0.0.1" 2>/dev/null
chmod 644 "$OUT/privkey.pem"   # read by the nginx container (non-root worker); test certificate only
echo "wrote $OUT/fullchain.pem and $OUT/privkey.pem"
