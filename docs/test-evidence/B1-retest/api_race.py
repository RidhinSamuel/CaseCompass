"""B1 retest (T-B1-2): a search in flight on one API process while the delete runs on the
other (uvicorn --workers 2, real Postgres, Redis, worker, MiniLM; LLM = quote_llm.py made slow
through its delay file). After the delete, no search may show the deleted text.
Usage: python api_race.py BASE_URL DELAY_FILE ROUNDS
"""
import json
import sys
import threading
import time
import uuid
from pathlib import Path

import httpx

BASE, DELAY_FILE, ROUNDS = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3])
SECRET = "ZEBRA-77 clause: the builder pays compensation at nine percent per annum for delay"
OTHER = "Interest on late payment of the price accrues at six percent per annum."
Q = "what compensation does the builder pay for delay"


def user():
    c = httpx.Client(base_url=BASE, timeout=60, headers={"Origin": "http://localhost:5189"})
    email = f"race-{uuid.uuid4().hex[:8]}@example.com"
    assert c.post("/api/auth/register", json={"email": email, "password": "supersecret1"}).status_code == 201
    tok = c.post("/api/auth/login", data={"username": email, "password": "supersecret1"}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    c.cookies.clear()
    return c


def wait_ready(c):
    for _ in range(240):
        if all(d["status"] == "ready" for d in c.get("/api/documents").json()):
            return
        time.sleep(0.25)
    raise SystemExit("documents not ready")


def search(c):
    r = c.post("/api/search", json={"query": Q, "case_id": "RACE"})
    return r.status_code, r.headers.get("x-cache"), r.headers.get("x-served-by"), r.json()


results = []
for rnd in range(ROUNDS):
    c = user()
    c.post("/api/documents", json={"title": "Note", "raw_text": OTHER, "case_id": "RACE"})
    doc = c.post("/api/documents", json={"title": "Secret", "raw_text": SECRET, "case_id": "RACE"}).json()["id"]
    wait_ready(c)
    DELAY_FILE.write_text("2.0")
    box = {}
    t = threading.Thread(target=lambda: box.update(r=search(user_c)), daemon=True)
    user_c = httpx.Client(base_url=BASE, timeout=60, headers=dict(c.headers))
    t.start()
    time.sleep(0.8)  # the search is now waiting for the slow LLM
    t0 = time.perf_counter()
    d = c.delete(f"/api/documents/{doc}")
    del_ms = (time.perf_counter() - t0) * 1000
    t.join(30)
    DELAY_FILE.write_text("0")
    inflight = box["r"]
    after = [search(c) for _ in range(3)]
    stale = [a for a in after if "ZEBRA-77" in json.dumps(a[3])]
    row = {"round": rnd, "delete_status": d.status_code, "delete_ms": round(del_ms),
           "in_flight": {"cache": inflight[1], "had_deleted_text": "ZEBRA-77" in json.dumps(inflight[3])},
           "after_delete": [a[1] for a in after], "stale_after_delete": len(stale)}
    results.append(row)
    print(json.dumps(row))
print(json.dumps({"rounds": ROUNDS, "rounds_with_stale_answers": sum(r["stale_after_delete"] > 0 for r in results)}))
