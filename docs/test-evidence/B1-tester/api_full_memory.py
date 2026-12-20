"""Tester (B1): Redis full.
(1) allkeys-lru (the compose policy): when full, old keys are evicted and the cache keeps working.
(2) noeviction (the Redis default, used by a plain or managed Redis that is not configured like
    compose): when full, reads still work but every write fails with OOM, so the version bump of
    a delete is lost and the deleted text is still served from the cache.
Usage: BASE=http://localhost:PORT python api_full_memory.py  (single-worker API on Redis 6391)"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import api_helpers  # noqa: E402

api_helpers.BASE = os.environ.get("BASE", api_helpers.BASE)
from api_helpers import R, paste, search, user, wait_ready  # noqa: E402

base_mem = R.info("memory")["used_memory"]


def fill(nbytes, prefix):
    for i in range(nbytes // 100_000):
        R.set(f"{prefix}:{i}", "x" * 100_000)


u = user("full")
doc = paste(u, "The maintenance charge is TWO-RUPEES-7 per square foot per month.", title="Maintenance")
wait_ready(u)
Q = "What is the maintenance charge per square foot?"

print("--- (1) allkeys-lru, maxmemory = current + 3 MB, then 6 MB of other keys written")
R.config_set("maxmemory-policy", "allkeys-lru")
R.config_set("maxmemory", str(base_mem + 3_000_000))
print("first, repeat:", search(u, Q)[2], search(u, Q)[2])
fill(6_000_000, "filler-lru")
print("after the filler (entry may be evicted):", [search(u, Q)[2] for _ in range(2)],
      "evicted_keys:", R.info("stats")["evicted_keys"])
for k in R.scan_iter("filler-lru:*"):
    R.delete(k)

print("--- (2) noeviction, memory filled to the limit after the answer was cached")
time.sleep(6)
R.config_set("maxmemory", "0")
R.config_set("maxmemory-policy", "noeviction")
Q2 = "What is the maintenance charge per square foot per month?"
print("first, repeat:", search(u, Q2)[2], search(u, Q2)[2])
fill(3_000_000, "filler-noev")
R.config_set("maxmemory", str(R.info("memory")["used_memory"] - 100_000))  # now over the limit
r = u.delete(f"/api/documents/{doc}")
print("DELETE:", r.status_code, "documents left:", len(u.get("/api/documents").json()))
time.sleep(6)  # breaker cooldown
for i in range(3):
    code, xc, cache, ms, j = search(u, Q2)
    print(f"after delete #{i + 1}: HTTP {code} cache={cache} "
          f"deleted_text_in_hits={'TWO-RUPEES-7' in str(j.get('hits'))}")
R.config_set("maxmemory", "64mb")
R.config_set("maxmemory-policy", "allkeys-lru")
for k in R.scan_iter("filler-noev:*"):
    R.delete(k)
