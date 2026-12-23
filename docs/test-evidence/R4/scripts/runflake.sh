#!/bin/bash
# runflake.sh PROXY_DELAY_MS N [extra env]   starts a delay proxy 18898 -> 18899 (each direction), runs the loop, stops the proxy
export NODE_PATH=/opt/node-tools/node_modules PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers
D=$1; N=$2; LABEL=$3
python3 /home/user/wt-retestR4/docs/test-evidence/R4/scripts/delay_proxy.py 18898 18899 $D > /dev/null 2>&1 &
P=$!; sleep 1
BASE=https://localhost:15443 N=$N node /home/user/wt-retestR4/docs/test-evidence/R4/scripts/flake_logout.js $LABEL 2>&1 | tail -1
kill $P
