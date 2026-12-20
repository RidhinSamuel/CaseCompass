"""Tester (B1): latency of miss / exact hit / semantic hit through the real API.
Usage: BASE=http://localhost:PORT LABEL=... python measure_latency.py  -> appends to latency.jsonl"""
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(__file__))
import api_helpers  # noqa: E402

api_helpers.BASE = os.environ.get("BASE", api_helpers.BASE)
from api_helpers import search, upload, user, wait_ready  # noqa: E402

QUESTIONS = [  # (question, rewording with cosine >= 0.95 measured in semantic-pairs.json style)
    ("What rate of compensation applies for delay in possession?",
     "What compensation rate applies for the delay in possession?"),
    ("What did the court order the builder to pay?",
     "What was the builder ordered to pay by the court?"),
    ("When was possession promised to the buyer?", "When was the buyer promised possession?"),
    ("What interest is payable on the refund?", "What interest is payable on the refund amount?"),
    ("Is the force majeure defence valid?", "Is the defence of force majeure valid?"),
    ("What were the main arguments of the builder?", "What were the builder's main arguments?"),
    ("What is the limitation period?", "what is the limitation period"),
    ("What costs were awarded to the complainant?", "What costs were awarded to the complainant ?"),
]
u = user("lat")
upload(u, title="Meera Raghavan v Coastline")
wait_ready(u)
rows = {"miss": [], "hit": [], "semantic": [], "labels": []}
for q, q2 in QUESTIONS:
    for kind, text in (("miss", q), ("hit", q), ("semantic", q2)):
        code, xc, cache, ms, _ = search(u, text)
        rows[kind].append(round(ms, 1))
        rows["labels"].append(f"{kind}:{cache}:{code}")


def stat(v):
    s = sorted(v)
    return {"median": round(statistics.median(s), 1), "p95": s[min(len(s) - 1, int(0.95 * len(s)))],
            "n": len(s)}


out = {"label": os.environ.get("LABEL", "?"), **{k: stat(rows[k]) for k in ("miss", "hit", "semantic")},
       "outcomes": rows["labels"]}
print(json.dumps(out))
with open(os.path.join(os.path.dirname(__file__), "latency.jsonl"), "a") as f:
    f.write(json.dumps(out) + "\n")
