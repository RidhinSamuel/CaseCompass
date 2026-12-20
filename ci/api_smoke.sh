#!/usr/bin/env bash
# API smoke against a running compose stack (default: the nginx front door on :5173).
# Needs no secrets. Run by the "Docker • compose stack" CI job.
set -euo pipefail
BASE="${BASE:-http://localhost:5173}"
ORIGIN="${ORIGIN:-http://localhost:5173}"   # must be in CORS_ORIGINS (CSRF check)
JAR="$(mktemp)"
EMAIL="smoke-$(date +%s)@example.com"
PASS="correct-horse-battery"

# jq-free JSON field read
jget() { python3 -c "import sys,json; print(json.load(sys.stdin)$1)"; }

curl -fsS "$BASE/api/auth/me" -o /dev/null -w "" && { echo "me without login should fail"; exit 1; } || true

echo "register"
curl -fsS -X POST "$BASE/api/auth/register" -H "Origin: $ORIGIN" -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASS\",\"full_name\":\"Smoke Test\"}" -o /dev/null

echo "login (cookie)"
curl -fsS -c "$JAR" -X POST "$BASE/api/auth/login" -H "Origin: $ORIGIN" \
  --data-urlencode "username=$EMAIL" --data-urlencode "password=$PASS" -o /dev/null
grep -q cc_access "$JAR" || { echo "no access cookie"; cat "$JAR"; exit 1; }

curl -fsS -b "$JAR" "$BASE/api/auth/me" | jget "['email']" | grep -qx "$EMAIL"

echo "upload pasted text"
DOC_ID=$(curl -fsS -b "$JAR" -X POST "$BASE/api/documents" -H "Origin: $ORIGIN" -H "Content-Type: application/json" \
  -d '{"title":"Smoke judgment","case_id":"SMOKE-1","raw_text":"The court held that the builder is liable to pay compensation at the rate of nine percent per annum for delay in handing over possession. The force majeure clause covers only six months of the delay."}' \
  | jget "['id']")

echo "wait for ingestion of $DOC_ID"
STATUS=""
for _ in $(seq 1 90); do
  STATUS=$(curl -fsS -b "$JAR" "$BASE/api/documents/$DOC_ID" | jget "['status']")
  [ "$STATUS" = "ready" ] && break
  [ "$STATUS" = "failed" ] && break
  sleep 2
done
[ "$STATUS" = "ready" ] || { echo "document status: $STATUS"; exit 1; }

echo "search"
RESP=$(curl -fsS -b "$JAR" -X POST "$BASE/api/search" -H "Origin: $ORIGIN" -H "Content-Type: application/json" \
  -d '{"query":"What rate of compensation for delay in possession?","top_k":3}')
echo "$RESP" | python3 -c "
import sys, json
r = json.load(sys.stdin)
assert r['answer'].startswith('FAKE-LLM-ANSWER'), r['answer']
assert r['hits'], 'no retrieval hits'
h = r['hits'][0]
assert h['document_id'] == '$DOC_ID' and 'compensation' in h['content'], h
print('hits:', len(r['hits']), 'top score:', round(h['score'], 3))
"

echo "logout"
curl -fsS -b "$JAR" -c "$JAR" -X POST "$BASE/api/auth/logout" -H "Origin: $ORIGIN" -o /dev/null
if curl -fsS -b "$JAR" "$BASE/api/auth/me" -o /dev/null 2>&1; then echo "session still valid after logout"; exit 1; fi
echo "SMOKE OK"
