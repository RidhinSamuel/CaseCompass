#!/bin/bash
# run_nginx_spoof.sh OUTFILE: attackers send random X-Forwarded-For / X-Real-IP THROUGH an nginx that has the shipped
# proxy_set_header lines (nginx-reduced.conf); the victim is measured through the same nginx.
OUT=$1; SCR=${SCRATCH:?}; HERE=$(cd "$(dirname "$0")" && pwd)
export PDF_DIR=${PDF_DIR:?} JWT_SECRET_KEY=${JWT_SECRET_KEY:?}
sed "s|/tmp/claude-0/s/060320095342/scratchpad/td8|$SCR|g" "$HERE/nginx-reduced.conf" > "$SCR/nginx/nginx.conf"
redis-cli -n 7 flushdb >/dev/null
"$HERE/serve.sh" 18540 redis://localhost:6379/7 > "$OUT.serve.log" 2>&1 &
SRV=$!
nginx -p "$SCR/nginx" -c "$SCR/nginx/nginx.conf" > "$OUT.nginx.log" 2>&1 &
NG=$!
for i in $(seq 90); do curl -sf http://127.0.0.1:18540/health >/dev/null && curl -sf http://127.0.0.1:18541/health >/dev/null && break; sleep 0.5; done
export BASE=http://127.0.0.1:18541 SERVER_PID=$SRV
for r in 1 2; do
  echo -n "via nginx, 8 addresses x 2 loops, random XFF/X-Real-IP, run $r: " >> "$OUT"
  ${PYBIN:-/home/user/wt-D8/backend/.venv/bin/python} "$HERE/td8.py" --n 8 --loops 2 --xff --dur 30 --run $((170 + r)) --label nginx-xff >> "$OUT" 2>&1
  sleep 12
done
kill $NG $SRV; wait 2>/dev/null
