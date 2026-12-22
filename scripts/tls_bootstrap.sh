#!/usr/bin/env bash
# First certificate from Let's Encrypt for docker-compose.prod.yml (CC-103), webroot mode.
# Needs DOMAIN and ACME_EMAIL in the environment (or .env.prod), a public DNS record for DOMAIN
# pointing at this host, and ports 80 and 443 reachable from the internet.
#
#   scripts/tls_bootstrap.sh
#
# nginx will not start without a certificate and certbot needs nginx on port 80 to answer the
# challenge, so: write a short-lived self-signed certificate, start nginx, remove it, ask certbot
# for the real one, reload nginx. Afterwards `docker compose ... --profile letsencrypt up -d` runs
# the certbot service that renews (checks twice a day, renews 30 days before expiry).
set -euo pipefail
cd "$(dirname "$0")/.."
: "${DOMAIN:?set DOMAIN}"
: "${ACME_EMAIL:?set ACME_EMAIL}"
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file "${ENV_FILE:-.env.prod}")
CERTS="${CERTS_DIR:-./certs}"
scripts/make_dev_cert.sh "$DOMAIN" "$CERTS"
"${COMPOSE[@]}" up -d frontend
rm -rf "$CERTS/live/$DOMAIN"
"${COMPOSE[@]}" run --rm --no-deps --entrypoint certbot certbot certonly --webroot -w /var/www/certbot \
  -d "$DOMAIN" --email "$ACME_EMAIL" --agree-tos --no-eff-email --non-interactive
"${COMPOSE[@]}" exec frontend nginx -s reload
echo "certificate installed for $DOMAIN"
