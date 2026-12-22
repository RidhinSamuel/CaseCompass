#!/usr/bin/env bash
# First certificate from Let's Encrypt for docker-compose.prod.yml (CC-103), webroot mode.
# Needs DOMAIN and ACME_EMAIL in the environment (or .env.prod), a public DNS record for DOMAIN
# pointing at this host, and ports 80 and 443 reachable from the internet.
#
#   scripts/tls_bootstrap.sh
#
# nginx will not start without a certificate and certbot needs nginx on port 80 to answer the
# challenge, so: write a short-lived self-signed placeholder (only when no certificate exists),
# start nginx, move the placeholder aside, ask certbot for the real one, reload nginx. An existing
# certificate is never touched: if live/DOMAIN/fullchain.pem exists and is not our placeholder
# the script stops (renew with `certbot renew`, see docs/deployment.md). The placeholder is removed only after
# certbot succeeded; if certbot fails it is put back so nginx keeps starting. (T-D9-3)
set -euo pipefail
cd "$(dirname "$0")/.."
: "${DOMAIN:?set DOMAIN}"
: "${ACME_EMAIL:?set ACME_EMAIL}"
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file "${ENV_FILE:-.env.prod}")
CERTS="${CERTS_DIR:-./certs}"
LIVE="$CERTS/live/$DOMAIN"
ASIDE="$CERTS/placeholder-$DOMAIN"

if [ -e "$LIVE/fullchain.pem" ] && [ ! -e "$LIVE/.placeholder" ]; then
  echo "A certificate for $DOMAIN already exists in $LIVE; not touching it." >&2
  echo "To renew: docker compose -f docker-compose.prod.yml --profile letsencrypt run --rm certbot renew" >&2
  exit 1
fi

if [ ! -e "$LIVE/fullchain.pem" ]; then
  scripts/make_dev_cert.sh "$DOMAIN" "$CERTS"
  touch "$LIVE/.placeholder"
fi
"${COMPOSE[@]}" up -d frontend

# certbot refuses a live/<DOMAIN> directory it did not create: move the placeholder away (nginx
# keeps the copy it loaded), and put it back if issuing fails.
rm -rf "$ASIDE"
mv "$LIVE" "$ASIDE"
restore() { [ -d "$ASIDE" ] && { rm -rf "$LIVE"; mkdir -p "$(dirname "$LIVE")"; mv "$ASIDE" "$LIVE"; echo "certbot failed; placeholder certificate restored" >&2; }; }
trap restore ERR
"${COMPOSE[@]}" run --rm --no-deps --entrypoint certbot certbot certonly --webroot -w /var/www/certbot \
  -d "$DOMAIN" --email "$ACME_EMAIL" --agree-tos --no-eff-email --non-interactive
trap - ERR
rm -rf "$ASIDE"
"${COMPOSE[@]}" exec frontend nginx -s reload
echo "certificate installed for $DOMAIN"
