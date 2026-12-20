"""Tester (B1): shared rate limits through Redis with two uvicorn workers, hostile keys, TTLs.
Usage: python api_rate_limits.py   (API with --workers 2, LOGIN_RATE_LIMIT_PER_MINUTE=5)"""
import collections
import os
import sys
import uuid

import httpx

sys.path.insert(0, os.path.dirname(__file__))
from api_helpers import BASE, ORIGIN, R  # noqa: E402

# A new TCP connection per request, so requests spread over both uvicorn workers.
c = httpx.Client(base_url=BASE, headers={"Origin": ORIGIN, "Connection": "close"}, timeout=30,
                 limits=httpx.Limits(max_keepalive_connections=0))
email = f"victim-{uuid.uuid4().hex[:6]}@example.com"
pids = collections.Counter()
codes = []
for i in range(9):
    r = c.post("/api/auth/login", data={"username": email, "password": "wrong-password"},
               headers={"X-Forwarded-For": f"10.9.{i}.1"})  # new IP each time: only the email limit
    codes.append(r.status_code)
print("9 failed logins, one email, 9 IPs, 2 workers:", codes)
print("  -> 401 count:", codes.count(401), "(limit 5 shared: expect 5)")

print("hostile keys (email and X-Forwarded-For): no 500, keys hashed, TTL set")
hostile = {
    "newline": "a\r\nSET cc:x 1\r\n@example.com",
    "huge 100k": "x" * 100_000 + "@example.com",
    "unicode": "ü\u202e\u200b😀@exämple.com",
    "glob chars": "*?[]{}@example.com",
    "redis key": "cc:test:qcv:*",
}
for name, value in hostile.items():
    try:
        r = c.post("/api/auth/login", data={"username": value, "password": "x"},
                   headers={"X-Forwarded-For": value.encode("utf-8", "surrogatepass")[:200].decode("latin-1")})
        print(f"  {name:22s} HTTP {r.status_code}")
    except Exception as exc:  # noqa: BLE001  header not sendable: send it in the body only
        r = c.post("/api/auth/login", data={"username": value, "password": "x"})
        print(f"  {name:22s} HTTP {r.status_code} (body only; header refused by the client: "
              f"{type(exc).__name__})")
r = c.post("/api/auth/login", content=b"username=%ED%B3%BF%FF%00%40e.com&password=x",
           headers={"Content-Type": "application/x-www-form-urlencoded"})
print(f"  {'invalid UTF-8 + NUL':22s} HTTP {r.status_code}")
keys = list(R.scan_iter("*", count=1000))
bad_names = [k for k in keys if any(s in k for s in ("example", "SET", "\n", "ü", "*?"))]
no_ttl = [(k, R.type(k)) for k in keys if R.ttl(k) == -1]
print("keys in Redis:", len(keys), "| keys containing user text:", bad_names)
print("keys without a TTL:", no_ttl)
print("by prefix:", collections.Counter(":".join(k.split(":")[:3]) for k in keys))
print("longest key length:", max(len(k) for k in keys))
