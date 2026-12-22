#!/bin/bash
# run_all.sh LABEL BACKEND_DIR PORT REDIS_URL|"" OUTFILE : idle latency, then 3 runs of each scenario.
LABEL=$1; BACKEND=$2; PORT=$3; REDIS=$4; OUT=$5
HERE=$(cd "$(dirname "$0")" && pwd)
export PDF_DIR=${PDF_DIR:?} BASE=http://127.0.0.1:$PORT JWT_SECRET_KEY=${JWT_SECRET_KEY:?}
PY=/home/user/wt-D8/backend/.venv/bin/python
[ -n "$REDIS" ] && redis-cli -p "${REDIS##*:}" flushall >/dev/null
"$HERE/serve.sh" "$BACKEND" "$PORT" "$REDIS" > /tmp/claude-0/s/060320095342/scratchpad/serve-$LABEL.log 2>&1 &
SRV=$!
for i in $(seq 40); do curl -s "$BASE/health" >/dev/null && break; sleep 0.5; done
echo "$LABEL" > "$OUT"
BLOCK=${BLOCK0:-0}
[ -z "$SKIP_IDLE" ] && { echo -n "$LABEL " >> "$OUT"; $PY "$HERE/fair8.py" idle --run $BLOCK >> "$OUT"; }; BLOCK=$((BLOCK+1))
for sc in ${SCENARIOS:-churn3 ips6 ips8 ips16}; do
  for r in 1 2 3; do
    echo -n "$LABEL run$r " >> "$OUT"; $PY "$HERE/fair8.py" $sc --run $BLOCK --dur 30 >> "$OUT" 2>&1; BLOCK=$((BLOCK+1))
    sleep 12
  done
done
kill $SRV; wait $SRV 2>/dev/null
