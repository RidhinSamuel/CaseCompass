"""B1 retest (T-B1-1, new defect T-B1-10): with semantic matching switched on at the former
default (API copy started with QUERY_CACHE_SEMANTIC_THRESHOLD=0.95, real MiniLM, the tester's
echo_llm.py, whose answer repeats the question it was asked), ask the first question of a pair,
then the second: a `semantic-hit` whose answer names the FIRST question is a wrong reuse.
Usage: python api_semantic_guard.py BASE EMAIL PASSWORD
"""
import json
import sys
import uuid

import httpx

BASE, EMAIL, PASSWORD = sys.argv[1:4]
PAIRS = [
    ("Must the builder pay compensation for the delay?", "May the builder pay compensation for the delay?"),
    ("Can the buyer cancel the agreement?", "Must the buyer cancel the agreement?"),
    ("Is interest payable by the builder?", "Is interest payable to the builder?"),
    ("Does interest run from the date of possession?", "Does interest run to the date of possession?"),
    ("Are all the claims of the buyer allowed?", "Are some of the claims of the buyer allowed?"),
    ("Is the refund > 10 lakh?", "Is the refund < 10 lakh?"),
    ("Does section 18(a) apply to the builder?", "Does section 18(i) apply to the builder?"),
    ("Has the builder sued the buyer?", "Has the builder been sued by the buyer?"),
    # control: a genuine paraphrase the guard is meant to allow
    ("Is the builder liable for delay in possession?", "Is the builder liable for the delay in possession?"),
]
c = httpx.Client(base_url=BASE, timeout=60)
tok = c.post("/api/auth/login", data={"username": EMAIL, "password": PASSWORD}).json()["access_token"]
c.headers["Authorization"] = f"Bearer {tok}"
c.cookies.clear()
wrong = 0
for first, second in PAIRS:
    case = "LAT"
    a = c.post("/api/search", json={"query": first, "case_id": case}).json()
    r = c.post("/api/search", json={"query": second, "case_id": case})
    b = r.json()
    reused = r.headers.get("x-cache") == "semantic-hit" and first in b["answer"]
    wrong += reused and (first, second) != PAIRS[-1]
    print(json.dumps({"first": first, "second": second, "first_cache": a.get("cache"),
                      "second_cache": r.headers.get("x-cache"), "answer_shown_for_second": b["answer"][:120],
                      "wrong_reuse": reused if (first, second) != PAIRS[-1] else None}))
print(json.dumps({"different_answer_pairs": len(PAIRS) - 1, "served_the_other_answer": wrong}))
