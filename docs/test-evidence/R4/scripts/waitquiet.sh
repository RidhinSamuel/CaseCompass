#!/bin/bash
# waitquiet.sh [MAX_BUSY_PERCENT=30] [MAX_WAIT_S=300]: wait until the whole box (other agents included) uses at most
# MAX_BUSY_PERCENT of its CPU over a 4 s sample, or give up after MAX_WAIT_S. Prints "busy=<pct> load1=<x> waited=<s>".
MAXB=${1:-30}; MAXW=${2:-300}; t0=$SECONDS
sample() { read -r _ a1 b1 c1 d1 e1 f1 g1 _ < /proc/stat; sleep 4; read -r _ a2 b2 c2 d2 e2 f2 g2 _ < /proc/stat
  tot=$(( (a2+b2+c2+d2+e2+f2+g2) - (a1+b1+c1+d1+e1+f1+g1) )); idle=$(( (d2+e2) - (d1+e1) )); echo $(( 100 * (tot - idle) / (tot > 0 ? tot : 1) )); }
while :; do b=$(sample); [ "$b" -le "$MAXB" ] && break; [ $((SECONDS - t0)) -ge "$MAXW" ] && break; sleep 5; done
echo "busy=$b load1=$(cut -d' ' -f1 /proc/loadavg) waited=$((SECONDS - t0))"
