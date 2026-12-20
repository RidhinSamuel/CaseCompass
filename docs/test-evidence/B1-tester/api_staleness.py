"""Tester (B1): staleness (pending, delete, delete while Redis is down)  against the running API + worker + Redis.
Usage: WORKER_PID=<pid> REDIS_PID=<pid> python api_staleness.py"""
import json
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from api_helpers import R, paste, search, user, wait_ready  # noqa: E402

WORKER, REDIS = int(os.environ["WORKER_PID"]), int(os.environ["REDIS_PID"])
SECRET = "ZEBRA-7731 penalty clause"


def show(label, res):
    code, xc, cache, ms, j = res
    texts = " ".join(h["content"] for h in j.get("hits", []))
    print(f"{label:58s} {code} cache={cache} {ms:7.1f} ms secret_in_hits={SECRET in texts}")
    return j


A = user("stale")
paste(A, "The rent is due on the fifth day of each month under clause 4.", title="Lease")
wait_ready(A)
Q = "What does the agreement say about the ZEBRA-7731 penalty clause and rent?"
print("--- a document pending during the search is never cached")
os.kill(WORKER, signal.SIGSTOP)
doc = paste(A, f"The {SECRET} doubles the rent after a late payment.", title="Addendum")
show("search while the addendum is pending", search(A, Q))
show("same search again (must not be a hit)", search(A, Q))
os.kill(WORKER, signal.SIGCONT)
wait_ready(A)
show("after ingestion (miss, secret now found)", search(A, Q))
show("again (hit)", search(A, Q))
print("--- delete bumps the version")
A.delete(f"/api/documents/{doc}")
show("after delete (must be a miss, no secret)", search(A, Q))
doc2 = paste(A, f"The {SECRET} doubles the rent after a late payment.", title="Addendum 2")
wait_ready(A)
show("re-added: miss", search(A, Q))
show("re-added: hit", search(A, Q))
print("--- delete while Redis is frozen (SIGSTOP; the queued SET is applied when Redis resumes, so this is NOT a lost bump: see api-lost-bump.txt)")
os.kill(REDIS, signal.SIGSTOP)
t = time.perf_counter()
r = A.delete(f"/api/documents/{doc2}")
print(f"DELETE while Redis frozen: HTTP {r.status_code} in {(time.perf_counter() - t) * 1000:.0f} ms")
os.kill(REDIS, signal.SIGCONT)
time.sleep(6)  # breaker cooldown in both API workers
for i in range(4):  # two uvicorn workers: ask a few times
    show(f"after Redis is back #{i + 1} (stale if secret_in_hits)", search(A, Q))

