#!/bin/sh
# Mounted into /docker-entrypoint.d/ by docker-compose.prod.yml (CC-103). Runs before nginx starts
# (the image's entrypoint runs these only when the command is `nginx`); leaves a background loop
# that reloads nginx every 12 h so a certificate renewed by certbot is picked up.
( while :; do sleep 12h; nginx -s reload; done ) >/dev/null 2>&1 &
