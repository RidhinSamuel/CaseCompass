#!/bin/bash
# run_kill9.sh OUTFILE: start the API (2 workers, Redis db 7), kill -9 one worker during hostile parses, observe.
OUT=$1; PORT=18550
HERE=$(cd "$(dirname "$0")" && pwd)
export PDF_DIR=${PDF_DIR:?} BASE=http://127.0.0.1:$PORT JWT_SECRET_KEY=${JWT_SECRET_KEY:?}
redis-cli -n 7 flushdb >/dev/null
"$HERE/serve.sh" $PORT redis://localhost:6379/7 > "$OUT.serve.log" 2>&1 &
SRV=$!; export SERVER_PID=$SRV
for i in $(seq 60); do curl -s "$BASE/health" >/dev/null && break; sleep 0.5; done
{ ${PYBIN:-/home/user/wt-D8/backend/.venv/bin/python} "$HERE/kill9.py"
  echo "redis usage keys after: $(redis-cli -n 7 keys 'cc:test:pdfr:*' | wc -l) (ttl of one: $(redis-cli -n 7 ttl "$(redis-cli -n 7 keys 'cc:test:pdfr:u:*' | head -1)"))"
} > "$OUT" 2>&1
kill $SRV; wait $SRV 2>/dev/null
