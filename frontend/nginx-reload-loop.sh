#!/bin/sh
# Mounted into /docker-entrypoint.d/ by docker-compose.prod.yml (CC-103). Runs before nginx starts
# (the image's entrypoint runs these only when the command is `nginx`); leaves a background loop
# that reloads nginx every 12 h so a certificate renewed by certbot is picked up. Output goes to
# the container log: a failed reload (for example an unreadable renewed key; nginx then keeps the
# old certificate) is logged to stderr instead of being lost (T-D9-9). The certbot service's
# healthcheck turns unhealthy when the served certificate is close to expiry.
(
  while :; do
    sleep 12h
    if nginx -t >&2; then
      nginx -s reload || echo "nginx-reload-loop: reload failed" >&2
    else
      echo "nginx-reload-loop: nginx -t failed, not reloading" >&2
    fi
  done
) &
