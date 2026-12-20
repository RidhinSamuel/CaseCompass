"""Measure search latency: cache miss vs exact hit vs semantic hit (CC-061 evidence).

Run from `backend/` against a running API (with Redis) and an ingest worker, for example:

    python ../docs/test-evidence/B1/measure_cache_latency.py http://localhost:18000 \
        --label "fake LLM, 0 s" --out ../docs/test-evidence/B1/latency-fake-llm.json

It registers a throw-away user, uploads the sample judgment and some notes, waits until they
are ingested, then times `POST /api/search` over HTTP (loopback, keep-alive). Each pair is
(question, rewording). Per pair: the question once (miss), the same question again (exact hit),
the rewording (semantic hit when its cosine similarity to the question reaches the threshold).
The rewording's cosine is computed here with the same embedder the API uses.
"""
import argparse
import json
import statistics
import sys
import time
import uuid
from pathlib import Path

import httpx
import numpy as np

PAIRS = [
    ("What interest rate did the court award the buyer for the delay in possession?",
     "Which interest rate did the court award the buyer for the delay in possession?"),
    ("Did the COVID-19 lockdown excuse the builder from the delay?",
     "Did the COVID-19 lockdown excuse the builder for the delay?"),
    ("What was the total price of Flat No. B-704?",
     "What was the total price of the Flat No. B-704?"),
    ("When was possession finally offered to the appellant?",
     "When was possession finally offered to the appellant buyer?"),
    ("What percentage of the price had the appellant paid by December 2019?",
     "What percentage of the price had the appellant paid by December 2019 ?"),
    ("Who decided the civil appeal and on what date?",
     "Who decided the civil appeal, and on what date?"),
    ("What did the State Consumer Commission award for the delay?",
     "What did the State Consumer Commission award for the delay in possession?"),
    ("What is the project the flat was booked in called?",
     "What is the name of the project the flat was booked in?"),
    ("Was a shortage of construction workers accepted as a defence?",
     "Was a shortage of construction workers accepted as a defence by the court?"),
    ("What was the booking date of the flat?",
     "What was the date of the booking of the flat?"),
]
SAMPLE_PDF = Path(__file__).resolve().parents[3] / "samples" / "Meera_Raghavan_v_Coastline_Builders.pdf"
NOTES = [
    "Interest at six percent per annum is the usual measure of compensation for delayed "
    "possession of a flat, as applied by consumer commissions.",
    "Force majeure clauses are read narrowly: the party relying on them must show that the "
    "event actually prevented performance for the period claimed.",
]
ORIGIN = "http://localhost:5173"


def cosine(a, b) -> float:
    a, b = np.asarray(a, "f4"), np.asarray(b, "f4")
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def timed(client, body):
    t0 = time.perf_counter()
    r = client.post("/api/search", json=body)
    ms = (time.perf_counter() - t0) * 1000
    r.raise_for_status()
    return ms, r.headers["X-Cache"], r.json()


def summary(values):
    values = sorted(values)
    p95 = values[min(len(values) - 1, int(round(0.95 * (len(values) - 1))))]
    return {"n": len(values), "median_ms": round(statistics.median(values), 1),
            "p95_ms": round(p95, 1), "min_ms": round(values[0], 1), "max_ms": round(values[-1], 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    from app.services.embeddings import embed_query  # same embedder as the API

    client = httpx.Client(base_url=args.base, headers={"Origin": ORIGIN}, timeout=120)
    email = f"latency-{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/auth/register", json={"email": email, "password": "supersecret"}).raise_for_status()
    client.post("/api/auth/login", data={"username": email, "password": "supersecret"}).raise_for_status()
    with SAMPLE_PDF.open("rb") as fh:
        client.post("/api/documents/upload", data={"title": "Meera Raghavan v Coastline"},
                    files={"file": ("sample.pdf", fh, "application/pdf")}).raise_for_status()
    for i, note in enumerate(NOTES):
        client.post("/api/documents", json={"title": f"Note {i + 1}", "raw_text": note}).raise_for_status()
    for _ in range(120):
        statuses = {d["status"] for d in client.get("/api/documents").json()}
        if statuses == {"ready"}:
            break
        time.sleep(1)
    else:
        sys.exit(f"documents not ready: {statuses}")

    timed(client, {"query": "warm-up question about nothing in particular", "top_k": 5})  # model load

    miss, exact, semantic, rows = [], [], [], []
    for question, rewording in PAIRS:
        ms, state, first = timed(client, {"query": question, "top_k": 5})
        assert state == "miss", (question, state)
        miss.append(ms)
        ms, state, again = timed(client, {"query": question, "top_k": 5})
        assert state == "hit" and again["answer"] == first["answer"], (question, state)
        exact.append(ms)
        sim = cosine(embed_query(question), embed_query(rewording))
        ms, state, _ = timed(client, {"query": rewording, "top_k": 5})
        if state == "semantic-hit":
            semantic.append(ms)
        rows.append({"question": question, "rewording": rewording,
                     "cosine": round(sim, 4), "rewording_result": state, "rewording_ms": round(ms, 1)})

    stats = client.get("/api/system/cache").json()
    result = {
        "label": args.label,
        "threshold": stats["semantic_threshold"],
        "miss": summary(miss), "exact_hit": summary(exact),
        "semantic_hit": summary(semantic) if semantic else None,
        "rewordings": rows,
        "server_counters": {k: stats[k] for k in ("hits", "semantic_hits", "misses", "stored")},
    }
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("label", "miss", "exact_hit", "semantic_hit")}, indent=2))
    for row in rows:
        print(f"{row['cosine']:.4f} {row['rewording_result']:<13} {row['rewording_ms']:>7.1f} ms  {row['rewording']}")


if __name__ == "__main__":
    main()
