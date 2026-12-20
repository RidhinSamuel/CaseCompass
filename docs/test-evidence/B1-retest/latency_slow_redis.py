"""B1 retest (T-B1-6): search latency through the REAL stack (single-worker uvicorn, Postgres,
real MiniLM embedder and re-ranker, quote_llm.py answering at once) with Redis behind the
tester's delay proxy. Each API copy points at its own proxy; one has no Redis.
For every copy: 20 new questions asked twice (first = miss, second = would-be hit).
Usage: python latency_slow_redis.py EMAIL PASSWORD [PORT,PORT,...] [N_QUESTIONS]
(set the LLM delay file of quote_llm.py beforehand to simulate a slow model)
"""
import json
import statistics
import sys
import time
import uuid

import httpx

EMAIL, PASSWORD = sys.argv[1], sys.argv[2]
ONLY = {int(p) for p in sys.argv[3].split(",")} if len(sys.argv) > 3 else None
N = int(sys.argv[4]) if len(sys.argv) > 4 else 20
COPIES = [("no Redis", 18335), ("+0 ms", 18330), ("+30 ms", 18331), ("+60 ms", 18332),
          ("+100 ms", 18333), ("+250 ms", 18334)]
TOPICS = ["compensation for delay", "interest on refund", "possession date", "carpet area",
          "cancellation charges", "force majeure", "occupancy certificate", "the buyer's dues",
          "the tribunal's order", "costs of the complaint", "the agreement for sale",
          "maintenance charges", "the parking slot", "the completion date", "the RERA section",
          "the builder's defence", "the refund amount", "the appeal", "the hearing", "penalty"]


def client(port):
    c = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=60)
    tok = c.post("/api/auth/login", data={"username": EMAIL, "password": PASSWORD}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    c.cookies.clear()
    return c


def ask(c, q):
    t = time.perf_counter()
    r = c.post("/api/search", json={"query": q, "case_id": "LAT"})
    assert r.status_code == 200, r.text
    return (time.perf_counter() - t) * 1000, r.headers.get("x-cache"), time.time()


def med(xs):
    return round(statistics.median(xs), 1)


tag = uuid.uuid4().hex[:6]
for name, port in COPIES:
    if ONLY and port not in ONLY:
        continue
    c = client(port)
    ask(c, f"warm up {tag} {port}")  # model warm-up, not counted
    miss, hit, seen = [], [], {}
    for topic in TOPICS[:N]:
        q = f"what does the judgment say about {topic} ({tag} {port})"
        for bucket in (miss, hit):
            ms, xc, at = ask(c, q)
            bucket.append(ms)
            seen[xc] = seen.get(xc, 0) + 1
    row = {"redis": name, "port": port, "first_ask_median_ms": med(miss),
           "second_ask_median_ms": med(hit), "first_p95": round(sorted(miss)[int(0.95 * (N - 1))], 1),
           "second_p95": round(sorted(hit)[int(0.95 * (N - 1))], 1), "x_cache": seen}
    print(json.dumps(row), flush=True)
    if name == "+100 ms" and N == 20:  # 20 s of back-to-back searches: how often does the breaker re-probe?
        t0, events = time.time(), []
        i = 0
        while time.time() - t0 < 20:
            i += 1
            ms, xc, at = ask(c, f"breaker timeline question {i} ({tag})")
            events.append((round(at - t0, 2), xc, round(ms)))
        non_bypass = [e for e in events if e[1] != "bypass"]
        print(json.dumps({"redis": name, "20s_timeline": {"searches": len(events),
              "non_bypass_(t_s, x-cache, ms)": non_bypass,
              "bypass_median_ms": med([e[2] for e in events if e[1] == "bypass"])}}), flush=True)
