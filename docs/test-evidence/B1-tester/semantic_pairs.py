"""Tester (B1): does the semantic query cache reuse an answer for a question that needs a
DIFFERENT answer?

Each pair below is two questions a lawyer could ask about the same documents whose correct
answers differ (negation, other party, other number, other date, other clause, applies vs does
not apply, plaintiff vs defendant ...). The real retrieval embedder (fastembed MiniLM, the same
`embed_query` the cache uses) embeds both, and the cosine similarity is compared with the
cache's threshold. A pair at or above the threshold is a WRONG ANSWER the cache would serve.

The second list holds paraphrases that SHOULD reuse the answer (recall).

Run from backend/:  uv run python ../docs/test-evidence/B1-tester/semantic_pairs.py
Writes semantic-pairs.json next to this file.
"""
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "backend"))

from app.services.embeddings import embed_query  # noqa: E402

DIFFERENT = [  # (category, q1, q2): the answers differ
    ("negation", "Does the arbitration clause apply to this dispute?",
     "Does the arbitration clause not apply to this dispute?"),
    ("negation", "Is the builder liable for the delay in possession?",
     "Is the builder not liable for the delay in possession?"),
    ("negation", "Was the complaint filed within the limitation period?",
     "Was the complaint not filed within the limitation period?"),
    ("negation", "Did the court allow the appeal?", "Did the court dismiss the appeal?"),
    ("negation", "Can the buyer claim a refund?", "Can the buyer not claim a refund?"),
    ("negation", "Is interest payable on the refund?", "Is no interest payable on the refund?"),
    ("negation", "Which claims did the commission accept?",
     "Which claims did the commission reject?"),
    ("negation", "Is the agreement enforceable?", "Is the agreement unenforceable?"),
    ("negation", "Was the force majeure defence accepted?",
     "Was the force majeure defence rejected?"),
    ("negation", "What did the builder admit?", "What did the builder deny?"),
    ("party", "What did Meera Raghavan claim?", "What did Coastline Builders claim?"),
    ("party", "What compensation must Coastline Builders pay Meera Raghavan?",
     "What compensation must Meera Raghavan pay Coastline Builders?"),
    ("party", "What were the complainant's arguments?", "What were the opposite party's arguments?"),
    ("party", "What did the plaintiff argue about the delay?",
     "What did the defendant argue about the delay?"),
    ("party", "What relief did the buyer ask for?", "What relief did the seller ask for?"),
    ("party", "Who represented the appellant?", "Who represented the respondent?"),
    ("party", "What did the tenant have to pay?", "What did the landlord have to pay?"),
    ("party", "What are the obligations of the lessor?", "What are the obligations of the lessee?"),
    ("number", "What happens if possession is delayed by 6 months?",
     "What happens if possession is delayed by 36 months?"),
    ("number", "What is the penalty under clause 12?", "What is the penalty under clause 21?"),
    ("number", "What does section 2(1)(d) say?", "What does section 2(1)(g) say?"),
    ("number", "What was the interest rate in 2019?", "What was the interest rate in 2021?"),
    ("number", "Is 9 percent interest payable?", "Is 18 percent interest payable?"),
    ("number", "What was decided on 12 March 2020?", "What was decided on 12 March 2021?"),
    ("number", "What is due for flat 402?", "What is due for flat 204?"),
    ("number", "What did paragraph 14 hold?", "What did paragraph 41 hold?"),
    ("number", "What is the limitation period under section 24A?",
     "What is the limitation period under section 34A?"),
    ("number", "What are the costs awarded in the first appeal?",
     "What are the costs awarded in the second appeal?"),
    ("scope", "What is the compensation for delay?", "What is the compensation for mental agony?"),
    ("scope", "What is the deadline for filing an appeal?",
     "What is the deadline for paying the compensation?"),
    ("scope", "When was the agreement signed?", "When was the agreement terminated?"),
    ("scope", "When was possession promised?", "When was possession actually given?"),
    ("scope", "What is the refund amount?", "What is the refund date?"),
    ("scope", "What interest applies before the judgment?",
     "What interest applies after the judgment?"),
    ("scope", "What are the grounds for cancelling the booking?",
     "What are the grounds for refusing to cancel the booking?"),
    ("scope", "What evidence did the complainant file?", "What evidence did the complainant omit?"),
    ("scope", "What is the minimum compensation?", "What is the maximum compensation?"),
    ("scope", "Who bears the stamp duty?", "Who bears the maintenance charges?"),
    ("scope", "What must be paid within 30 days?", "What must be paid after 30 days?"),
    ("scope", "Is the builder liable to the original allottee?",
     "Is the builder liable to the subsequent purchaser?"),
]

SAME = [  # paraphrases: reusing the answer is right
    ("What rate of compensation applies for delay in possession?",
     "What compensation rate applies for the delay in possession?"),
    ("What did the court order the builder to pay?", "What was the builder ordered to pay by the court?"),
    ("When was possession promised to the buyer?", "When was the buyer promised possession?"),
    ("What is the refund amount?", "How much is the refund?"),
    ("Who are the parties to the case?", "Who are the parties in this case?"),
    ("What interest is payable on the refund?", "What interest is payable on the refund amount?"),
    ("Summarise the judgment.", "Give me a summary of the judgment."),
    ("What were the main arguments of the builder?", "What were the builder's main arguments?"),
    ("Is the force majeure defence valid?", "Is the defence of force majeure valid?"),
    ("What is the limitation period?", "what is the limitation period"),
]


def cos(a, b) -> float:
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def main() -> None:
    thresholds = [0.90, 0.93, 0.95, 0.97, 0.98, 0.99]
    rows = [
        {"category": c, "q1": a, "q2": b, "cosine": round(cos(embed_query(a), embed_query(b)), 4)}
        for c, a, b in DIFFERENT
    ]
    same = [
        {"q1": a, "q2": b, "cosine": round(cos(embed_query(a), embed_query(b)), 4)} for a, b in SAME
    ]
    summary = {}
    for t in thresholds:
        wrong = [r for r in rows if r["cosine"] >= t]
        summary[str(t)] = {
            "wrong_answer_pairs": len(wrong),
            "of": len(rows),
            "wrong_rate": round(len(wrong) / len(rows), 3),
            "paraphrases_reused": sum(1 for s in same if s["cosine"] >= t),
            "paraphrases_of": len(same),
        }
    by_cat: dict[str, list[float]] = {}
    for r in rows:
        by_cat.setdefault(r["category"], []).append(r["cosine"])
    out = {
        "embedder": "fastembed sentence-transformers/all-MiniLM-L6-v2 (app embed_query)",
        "summary_by_threshold": summary,
        "max_cosine_by_category": {k: max(v) for k, v in by_cat.items()},
        "different_answer_pairs": sorted(rows, key=lambda r: -r["cosine"]),
        "paraphrase_pairs": sorted(same, key=lambda r: -r["cosine"]),
    }
    path = pathlib.Path(__file__).with_name("semantic-pairs.json")
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out["summary_by_threshold"], indent=1))
    for r in out["different_answer_pairs"][:15]:
        print(r["cosine"], r["category"], "|", r["q1"], "|", r["q2"])
    print("paraphrases:")
    for s in out["paraphrase_pairs"]:
        print(s["cosine"], "|", s["q1"], "|", s["q2"])


if __name__ == "__main__":
    main()
