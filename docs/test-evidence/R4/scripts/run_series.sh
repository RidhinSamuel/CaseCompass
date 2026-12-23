#!/bin/bash
# run_series.sh LABEL PORT REDIS_URL|"" OUTFILE SCENARIO_FILE [REPEATS]
# SCENARIO_FILE: one scenario per line, "NAME|td8.py arguments". Starts a fresh API (2 workers), runs each
# scenario REPEATS times (default 3) in its own address block, then stops only the API it started.
LABEL=$1; PORT=$2; REDIS=$3; OUT=$4; SC=$5; REP=${6:-3}
HERE=$(cd "$(dirname "$0")" && pwd)
export PDF_DIR=${PDF_DIR:?} BASE=http://127.0.0.1:$PORT JWT_SECRET_KEY=${JWT_SECRET_KEY:?}
PY=${PYBIN:-/home/user/wt-D13/backend/.venv/bin/python}
[ -n "$REDIS" ] && redis-cli -n "${REDIS##*/}" flushdb >/dev/null
"$HERE/serve.sh" "$PORT" "$REDIS" > "$OUT.serve.log" 2>&1 &
SRV=$!
export SERVER_PID=$SRV
for i in $(seq 60); do curl -s "$BASE/health" >/dev/null && break; sleep 0.5; done
BLOCK=${BLOCK0:-0}
echo "# $LABEL redis=${REDIS:-none}" >> "$OUT"
while IFS='|' read -r NAME ARGS; do
  [ -z "$NAME" ] && continue
  for r in $(seq $REP); do
    echo "$NAME run $r: $("$HERE/waitquiet.sh" "${QUIET_BUSY:-30}" "${QUIET_WAIT:-300}")" >> "$OUT.load"
    echo -n "{\"series\":\"$LABEL\",\"scenario\":\"$NAME\",\"run\":$r,\"result\":" >> "$OUT"
    $PY "$HERE/td8.py" $ARGS --run $BLOCK --label "$NAME" 2>&1 | tail -1 >> "$OUT"
    echo "}" >> "$OUT"
    BLOCK=$((BLOCK+1)); sleep 12
  done
done < "$SC"
kill $SRV; wait $SRV 2>/dev/null
