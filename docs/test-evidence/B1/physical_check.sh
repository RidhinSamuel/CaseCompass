#!/usr/bin/env bash
# Physical check of the query cache against a running API + Redis + ingest worker.
# Usage: physical_check.sh BASE REDIS_PORT   (kills and restarts the Redis it is told about,
# so only point it at a throw-away Redis). Output is saved as physical-check.txt.
# PAUSE_INGEST / RESUME_INGEST (optional shell commands) stop and restart the ingest worker so
# the "document still pending" step can be seen; without them the worker is just fast.
set -uo pipefail
BASE="${1:-http://localhost:18000}"; RPORT="${2:-6391}"
ORIGIN="http://localhost:5173"; JAR="$(mktemp)"
EMAIL="physical-$(date +%s)@example.com"
Q1='What interest rate did the court award the buyer for the delay in possession?'
Q2='Which interest rate did the court award the buyer for the delay in possession?'
search() {  # prints: label, HTTP code, X-Cache, total time, first 70 chars of the answer
  local label="$1" body="$2" out
  out=$(curl -sS -D - -o /tmp/b1_body.json -w 'TIME %{time_total}\n' -b "$JAR" -X POST "$BASE/api/search" \
        -H "Origin: $ORIGIN" -H 'Content-Type: application/json' -d "$body")
  printf '%-34s HTTP %s  X-Cache: %-12s %6.0f ms  hits=%s\n' "$label" \
    "$(echo "$out" | head -1 | cut -d' ' -f2)" \
    "$(echo "$out" | grep -i '^x-cache' | tr -d '\r' | cut -d' ' -f2)" \
    "$(echo "$out" | sed -n 's/^TIME //p' | awk '{print $1*1000}')" \
    "$(python3 -c "import json;print(len(json.load(open('/tmp/b1_body.json'))['hits']))")"
}
ready() { printf '%-34s %s\n' "GET /ready" "$(curl -sS -w ' (HTTP %{http_code})' "$BASE/ready")"; }
wait_ready_docs() { for _ in $(seq 1 90); do
  n=$(curl -sS -b "$JAR" "$BASE/api/documents" | python3 -c "import sys,json;print(sum(d['status']!='ready' for d in json.load(sys.stdin)))")
  [ "$n" = 0 ] && return; sleep 1; done; echo "documents not ready"; }

curl -sS -X POST "$BASE/api/auth/register" -H "Origin: $ORIGIN" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"supersecret\"}" -o /dev/null
curl -sS -c "$JAR" -X POST "$BASE/api/auth/login" -H "Origin: $ORIGIN" \
  --data-urlencode "username=$EMAIL" --data-urlencode "password=supersecret" -o /dev/null
curl -sS -b "$JAR" -X POST "$BASE/api/documents/upload" -H "Origin: $ORIGIN" -F 'title=Meera Raghavan v Coastline' \
  -F 'file=@samples/Meera_Raghavan_v_Coastline_Builders.pdf;type=application/pdf' -o /dev/null
wait_ready_docs
ready
echo "--- identical question twice, then a rewording (cosine 0.995)"
search "1 first search" "{\"query\":\"$Q1\"}"
search "2 identical search" "{\"query\":\"$Q1\"}"
search "3 reworded (Which instead of What)" "{\"query\":\"$Q2\"}"
echo "--- an upload invalidates this user's cache; a pending document keeps answers out of it"
eval "${PAUSE_INGEST:-true}"
curl -sS -b "$JAR" -X POST "$BASE/api/documents" -H "Origin: $ORIGIN" -H 'Content-Type: application/json' \
  -d '{"title":"Note","raw_text":"The tribunal later raised the interest rate for delay in possession to nine percent."}' -o /dev/null
search "4 after upload, doc pending" "{\"query\":\"$Q1\"}"
search "5 again, still pending: no cache" "{\"query\":\"$Q1\"}"
eval "${RESUME_INGEST:-true}"
wait_ready_docs
search "6 ingestion finished (new version)" "{\"query\":\"$Q1\"}"
search "7 again" "{\"query\":\"$Q1\"}"
echo "--- Redis killed (kill -9) while the API keeps running"
kill -9 "$(redis-cli -p "$RPORT" info server | awk -F: '/process_id/{print $2}' | tr -d '\r')"; sleep 0.5
search "8 first search after the kill" "{\"query\":\"$Q1\"}"
search "9 second search after the kill" "{\"query\":\"$Q1\"}"
ready
echo "--- Redis restarted (empty)"
redis-server --port "$RPORT" --save "" --appendonly no --maxmemory 64mb --maxmemory-policy allkeys-lru --daemonize yes \
  --dir "${REDIS_DIR:-/tmp}" --logfile "${REDIS_DIR:-/tmp}/r$RPORT.log" >/dev/null
sleep 6   # REDIS_COOLDOWN_SECONDS is 5
search "10 after Redis came back" "{\"query\":\"$Q1\"}"
search "11 identical again" "{\"query\":\"$Q1\"}"
ready
echo "--- cache counters (GET /api/system/cache)"
curl -sS -b "$JAR" "$BASE/api/system/cache" | python3 -m json.tool
