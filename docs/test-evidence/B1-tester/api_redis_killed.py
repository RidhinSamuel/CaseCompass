"""Tester (B1): Redis killed (kill -9): register, login, upload, ingest, search, delete, /ready.
Usage: REDIS_PID=<pid> REDIS_DIR=<dir> python api_redis_killed.py (restarts Redis at the end)"""
import os
import signal
import subprocess
import sys
import time

import httpx

sys.path.insert(0, os.path.dirname(__file__))
from api_helpers import BASE, paste, search, user, wait_ready  # noqa: E402

os.kill(int(os.environ["REDIS_PID"]), signal.SIGKILL)
time.sleep(0.5)
t = time.perf_counter()
u = user("killed")
print(f"register + login + /me with Redis killed: ok in {(time.perf_counter() - t) * 1000:.0f} ms")
doc = paste(u, "The security deposit is three months of rent.", title="Deposit")
wait_ready(u)
print("upload + ingestion with Redis killed: ready")
for i in range(3):
    code, xc, cache, ms, j = search(u, "What is the security deposit?")
    print(f"search #{i + 1}: HTTP {code} X-Cache={xc} {ms:.0f} ms")
print("DELETE:", u.delete(f"/api/documents/{doc}").status_code)
print("/ready:", httpx.get(BASE + "/ready").text)
print("/api/system/cache:", {k: v for k, v in u.get("/api/system/cache").json().items()
                             if k in ("enabled", "redis", "scope")})
d = os.environ["REDIS_DIR"]
subprocess.run(["redis-server", "--port", "6391", "--daemonize", "yes", "--save", "", "--appendonly",
                "no", "--enable-debug-command", "yes", "--maxmemory", "64mb", "--maxmemory-policy",
                "allkeys-lru", "--dir", d, "--logfile", f"{d}/r.log", "--pidfile", f"{d}/r.pid"],
               check=True)
time.sleep(6)
print("/ready after restart:", httpx.get(BASE + "/ready").text)
