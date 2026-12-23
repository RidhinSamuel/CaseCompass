#!/bin/sh
echo "docker $*" >> "$BOOT_LOG"
case "$*" in
  *" run "*certbot*) 
     case "$CERTBOT_MODE" in
       fail) exit 1;;
       hang) sleep 30; exit 0;;
       ok) mkdir -p "$CERTS_DIR/live/$DOMAIN"; echo REAL-NEW > "$CERTS_DIR/live/$DOMAIN/fullchain.pem"; echo REAL-NEW-KEY > "$CERTS_DIR/live/$DOMAIN/privkey.pem"; exit 0;;
     esac;;
esac
exit 0
