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

echo "upload PDF (read by the pdf_worker child process inside the backend image)"
PDF="$(mktemp --suffix=.pdf)"
python3 - "$PDF" <<'PY'
import sys
content = b"BT /F1 12 Tf 72 712 Td (Smoke PDF: the appeal is dismissed with costs.) Tj ET"
objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
out, offs = bytearray(b"%PDF-1.4\n"), []
for i, body in enumerate(objs, 1):
    offs.append(len(out))
    out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
xref = len(out)
out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
out += b"".join(b"%010d 00000 n \n" % o for o in offs)
out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
open(sys.argv[1], "wb").write(out)
PY
curl -fsS -b "$JAR" -X POST "$BASE/api/documents/upload" -H "Origin: $ORIGIN" \
  -F "title=Smoke PDF" -F "file=@$PDF;type=application/pdf" | python3 -c "
import sys, json
d = json.load(sys.stdin)
assert d['extraction']['page_count'] == 1 and d['extraction']['text_page_count'] == 1, d
print('PDF stored:', d['id'])
"
printf '%%PDF-1.4 not really a pdf' > "$PDF"
CODE=$(curl -sS -o /dev/null -w '%{http_code}' -b "$JAR" -X POST "$BASE/api/documents/upload" \
  -H "Origin: $ORIGIN" -F "title=Broken PDF" -F "file=@$PDF;type=application/pdf")
[ "$CODE" = "422" ] || { echo "broken PDF: expected 422, got $CODE"; exit 1; }
rm -f "$PDF"

echo "wait until every document of this user is ingested (a pending document keeps answers out of the cache)"
for _ in $(seq 1 90); do
  UNFINISHED=$(curl -fsS -b "$JAR" "$BASE/api/documents" | python3 -c "
import sys, json
print(sum(1 for d in json.load(sys.stdin) if d['status'] in ('pending', 'processing')))")
  [ "$UNFINISHED" = "0" ] && break
  sleep 2
done
[ "$UNFINISHED" = "0" ] || { echo "documents still unfinished: $UNFINISHED"; exit 1; }

echo "Redis is part of the stack and /ready reports it"
curl -fsS "${READY_URL:-http://localhost:8000/ready}" | jget "['redis']" | grep -qx up

echo "search"
SEARCH_BODY='{"query":"What rate of compensation for delay in possession?","top_k":3}'
RESP=$(curl -fsS -b "$JAR" -X POST "$BASE/api/search" -H "Origin: $ORIGIN" -H "Content-Type: application/json" \
  -d "$SEARCH_BODY")
echo "$RESP" | python3 -c "
import sys, json
r = json.load(sys.stdin)
assert r['answer'].startswith('FAKE-LLM-ANSWER'), r['answer']
assert r['hits'], 'no retrieval hits'
h = r['hits'][0]
assert h['document_id'] == '$DOC_ID' and 'compensation' in h['content'], h
print('hits:', len(r['hits']), 'top score:', round(h['score'], 3))
assert r['cache'] == 'miss', r['cache']
"

echo "search again: the second identical search is a cache hit with the same answer"
HDRS=$(mktemp)
RESP2=$(curl -fsS -D "$HDRS" -b "$JAR" -X POST "$BASE/api/search" -H "Origin: $ORIGIN" \
  -H "Content-Type: application/json" -d "$SEARCH_BODY")
grep -qi '^x-cache: hit' "$HDRS" || { echo "no X-Cache: hit header"; cat "$HDRS"; exit 1; }
printf '%s\n%s\n' "$RESP" "$RESP2" | python3 -c "
import sys, json
first, second = (json.loads(line) for line in sys.stdin)
assert second['cache'] == 'hit', second['cache']
assert second['answer'] == first['answer'] and second['hits'] == first['hits'], 'cached answer differs'
print('cache hit: same answer and sources')
"
rm -f "$HDRS"

echo "cache counters (login required)"
curl -fsS -b "$JAR" "$BASE/api/system/cache" | python3 -c "
import sys, json
c = json.load(sys.stdin)
assert c['redis'] == 'up' and c['hits'] >= 1 and c['misses'] >= 1, c
print('cache counters:', {k: c[k] for k in ('hits', 'semantic_hits', 'misses', 'stored')})
"

echo "logout"
curl -fsS -b "$JAR" -c "$JAR" -X POST "$BASE/api/auth/logout" -H "Origin: $ORIGIN" -o /dev/null
if curl -fsS -b "$JAR" "$BASE/api/auth/me" -o /dev/null 2>&1; then echo "session still valid after logout"; exit 1; fi
echo "SMOKE OK"
