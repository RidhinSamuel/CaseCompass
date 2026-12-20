"""Tester (B1): never-cache rules against the running API (LLM down, not-found, empty case).
Usage: LLM_PID=<pid of echo_llm.py> python api_never_cache.py  (restart echo_llm.py afterwards)"""
import os
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from api_helpers import paste, search, user, wait_ready  # noqa: E402

A = user("never")
paste(A, "The lease term is eleven months and renewable by mutual consent.", title="Lease")
wait_ready(A)
Q = "How long is the lease term?"
os.kill(int(os.environ["LLM_PID"]), signal.SIGTERM)
time.sleep(0.5)
for i in range(2):
    code, xc, cache, ms, j = search(A, Q)
    print(f"LLM down #{i + 1}: HTTP {code} X-Cache={xc} detail={j.get('detail')!r}")
here = os.path.dirname(os.path.abspath(__file__))
subprocess.Popen([sys.executable, os.path.join(here, "echo_llm.py"), "18092"],
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
time.sleep(1)
for i in range(2):
    code, xc, cache, ms, j = search(A, Q)
    print(f"LLM back #{i + 1}: HTTP {code} cache={cache}")
for i in range(2):
    code, xc, cache, ms, j = search(A, "Q", case="NO-SUCH-CASE")
    print(f"empty case #{i + 1}: HTTP {code} cache={cache} answer={j.get('answer')!r}")
