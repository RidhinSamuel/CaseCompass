"""Tester (B1): the same 9 failed logins with Redis stopped (in-process counting per worker), and
after a Redis restart (counters are lost: a fresh window). Usage: REDIS_PID=<pid> python ..."""
import os
import signal
import subprocess
import sys
import time
import uuid

import httpx

sys.path.insert(0, os.path.dirname(__file__))
from api_helpers import BASE, ORIGIN  # noqa: E402

# A new TCP connection per request, so requests spread over both uvicorn workers.
c = httpx.Client(base_url=BASE, headers={"Origin": ORIGIN, "Connection": "close"}, timeout=30,
                 limits=httpx.Limits(max_keepalive_connections=0))


def burst(label, email, n=9):
    codes = [c.post("/api/auth/login", data={"username": email, "password": "bad"},
                    headers={"X-Forwarded-For": f"10.8.{i}.{n}"}).status_code for i in range(n)]
    print(f"{label:52s} {codes} 401s={codes.count(401)}")


email = f"outage-{uuid.uuid4().hex[:6]}@example.com"
burst("Redis up (shared)", email)
os.kill(int(os.environ["REDIS_PID"]), signal.SIGKILL)
time.sleep(0.5)
burst("Redis killed: other email, in-process per worker", f"x{email}")
burst("Redis killed: first email again", email)
burst("Redis killed: a third email, 12 tries", f"y{email}", 12)
d = os.environ["REDIS_DIR"]
subprocess.run(["redis-server", "--port", "6391", "--daemonize", "yes", "--save", "", "--appendonly",
                "no", "--enable-debug-command", "yes", "--maxmemory", "64mb", "--maxmemory-policy",
                "allkeys-lru", "--dir", d, "--logfile", f"{d}/r.log", "--pidfile", f"{d}/r.pid"],
               check=True)
time.sleep(6)  # breaker cooldown
burst("Redis restarted (empty): first email again", email)
