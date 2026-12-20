"""Tester (B1): a delete whose version bump is lost while Redis is healthy again.
A short Redis stall (DEBUG SLEEP 1, longer than the 0.25 s timeout) opens the circuit breaker
in the API process (run it against a single-worker API: BASE=...); a DELETE during the 5 s cooldown never tells Redis; after the cooldown the
deleted text is served from the cache."""
import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
import api_helpers  # noqa: E402
api_helpers.BASE = os.environ.get("BASE", api_helpers.BASE)  # one uvicorn worker
from api_helpers import paste, search, user, wait_ready  # noqa: E402

SECRET = "OKAPI-4410 confidential settlement figure"
A = user("lostbump")
doc = paste(A, f"The {SECRET} is forty lakh rupees.", title="Settlement")
wait_ready(A)
Q = "What is the OKAPI-4410 confidential settlement figure?"
for i in range(2):
    code, xc, cache, ms, j = search(A, Q)
    print(f"before: {cache} deleted_text_in_hits={'forty lakh' in str(j.get('hits'))}")
sleeper = threading.Thread(target=lambda: subprocess.run(
    ["redis-cli", "-p", "6391", "DEBUG", "SLEEP", "1"], capture_output=True))
sleeper.start()
time.sleep(0.3)
# Trip the breaker in both uvicorn workers (each request may land on either).
A.get("/ready")  # times out after 0.25 s: breaker open for 5 s
sleeper.join()
r = A.delete(f"/api/documents/{doc}")
print("DELETE", r.status_code, "documents left:", len(A.get("/api/documents").json()))
time.sleep(6)  # cooldown over, Redis healthy
for i in range(3):
    code, xc, cache, ms, j = search(A, Q)
    print(f"after delete #{i + 1}: HTTP {code} cache={cache} deleted_text_in_hits={'forty lakh' in str(j.get('hits'))}")
