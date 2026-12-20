"""B1 retest (T-B1-6): circuit breaker open / close timing on the real stack (API copy on
port 18330, Redis 6431 direct). A cached question is asked every 0.2 s; Redis is stalled
once with DEBUG SLEEP 0.6 (longer than REDIS_TIMEOUT_SECONDS 0.25). Prints each search.
Usage: python breaker_recovery.py EMAIL PASSWORD
"""
import json
import subprocess
import sys
import time
import uuid

import httpx

c = httpx.Client(base_url="http://127.0.0.1:18330", timeout=60)
tok = c.post("/api/auth/login", data={"username": sys.argv[1], "password": sys.argv[2]}).json()["access_token"]
c.headers["Authorization"] = f"Bearer {tok}"
c.cookies.clear()
q = f"what does the judgment say about delay ({uuid.uuid4().hex[:6]})"
c.post("/api/search", json={"query": q, "case_id": "LAT"})
events = []
t0 = time.time()
stall = None
while time.time() - t0 < 9:
    if stall is None and time.time() - t0 > 1:
        stall = subprocess.Popen(["redis-cli", "-p", "6431", "DEBUG", "SLEEP", "0.6"], stdout=subprocess.DEVNULL)
        stall_at = time.time() - t0
        time.sleep(0.02)
    s = time.perf_counter()
    r = c.post("/api/search", json={"query": q, "case_id": "LAT"})
    events.append((round(time.time() - t0, 2), r.headers.get("x-cache"), round((time.perf_counter() - s) * 1000)))
    time.sleep(0.2)
stall.wait()
first_bypass = next(e for e in events if e[1] != "hit")
back = next(e for e in events if e[0] > first_bypass[0] and e[1] == "hit")
print(json.dumps({"stall_started_s": round(stall_at, 2), "first_non_hit": first_bypass,
                  "first_hit_again": back, "seconds_without_cache": round(back[0] - first_bypass[0], 2),
                  "events": events}))
