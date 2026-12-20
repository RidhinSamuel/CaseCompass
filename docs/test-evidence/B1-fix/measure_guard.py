"""B1 fix (T-B1-1): wrong-reuse and paraphrase hit rate of the semantic cache, with and without
the wording guard, on the tester's data (`../B1-tester/semantic-pairs.json`: 40 question pairs
that need DIFFERENT answers and 10 paraphrases, with the cosine the app's MiniLM embedder gave
each pair), plus 20 different-answer pairs written by the developer while hardening the guard (one of
them exposed an earlier, looser rule, so they are not an independent test set).

A pair is reused by the cache when cosine >= threshold (and, with the guard, when
`may_share_answer` also agrees). Run from backend/:
    uv run python ../docs/test-evidence/B1-fix/measure_guard.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from app.services.question_guard import may_share_answer  # noqa: E402

data = json.loads((Path(__file__).parent.parent / "B1-tester/semantic-pairs.json").read_text())
different, paraphrases = data["different_answer_pairs"], data["paraphrase_pairs"]

FRESH = [  # developer-written adversarial pairs; not independent of the guard's design
    ("Who won the appeal?", "Who lost the appeal?"),
    ("Did the court award costs to the tenant?", "Did the court award costs against the tenant?"),
    ("What is the notice period for termination?", "What is the notice period for renewal?"),
    ("Is the guarantor liable for the full sum?", "Is the guarantor liable for half the sum?"),
    ("What did the High Court decide?", "What did the Supreme Court decide?"),
    ("Was the contract signed before the deadline?", "Was the contract signed after the deadline?"),
    ("Does the clause bind the buyer?", "Does the clause bind the seller?"),
    ("What damages were awarded to Rao?", "What damages were awarded against Rao?"),
    ("When does the lease start?", "When does the lease end?"),
    ("Which witnesses supported the claimant?", "Which witnesses opposed the claimant?"),
    ("Is the penalty payable monthly?", "Is the penalty payable annually?"),
    ("What did the arbitrator hold on jurisdiction?", "What did the arbitrator hold on costs?"),
    ("Is the builder liable?", "Is the builder liable for interest?"),
    ("What did the builder admit?", "What did the builder admit about interest?"),
    ("What did the tribunal say about delay?", "What did the tribunal say about the second delay?"),
    ("Who pays the stamp duty?", "Who pays the registration fee?"),
    ("Was Meera Raghavan the complainant?", "Was Meera Raghavan the respondent?"),
    ("Can the order be appealed?", "Can the order be enforced?"),
    ("What is the refund amount?", "What is the refund percentage?"),
    ("Is the claim time-barred?", "Is the claim not time-barred?"),
]

print(f"{'threshold':>9} | {'wrong reuse, cosine only':>25} | {'wrong reuse, cosine + guard':>28} | "
      f"{'paraphrase hits, cosine only':>28} | {'paraphrase hits, cosine + guard':>31}")
for t in (0.95, 0.97, 0.98, 0.99):
    wrong = [p for p in different if p["cosine"] >= t]
    wrong_g = [p for p in wrong if may_share_answer(p["q1"], p["q2"])]
    hit = [p for p in paraphrases if p["cosine"] >= t]
    hit_g = [p for p in hit if may_share_answer(p["q1"], p["q2"])]
    print(f"{t:>9} | {len(wrong):>20} / 40 | {len(wrong_g):>23} / 40 | {len(hit):>23} / 10 | "
          f"{len(hit_g):>26} / 10")
print("guard alone (any cosine): different-answer pairs let through:",
      sum(may_share_answer(p["q1"], p["q2"]) for p in different), "/ 40; paraphrases let through:",
      sum(may_share_answer(p["q1"], p["q2"]) for p in paraphrases), "/ 10")
fresh_through = [p for p in FRESH if may_share_answer(*p)]
print(f"developer-written adversarial pairs let through: "
      f"{len(fresh_through)} / {len(FRESH)}")
print("default QUERY_CACHE_SEMANTIC_THRESHOLD=1.0: semantic matching off, 0 of 40 reused by construction")
