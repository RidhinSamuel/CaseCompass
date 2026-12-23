"""D4 tester: try to defeat the semantic cache's wording guard (T-B1-10) with NEW pairs, and
measure how often it wrongly rejects harmless paraphrases.

Written by the D4 tester, independently of the B1 tester's 40 pairs, the retester's 54 and the
developer's tests. Every ADVERSARIAL pair needs a DIFFERENT answer; every PARAPHRASE pair is the
same question in other words. Cosine similarity comes from the app's own embedder.

  wrong-reuse rate     = adversarial pairs for which `may_share_answer` is True (guard alone) and,
                         stricter, those that also reach cosine >= 0.95 (what the cache would do)
  paraphrase reject    = paraphrase pairs for which the guard says False

Run from backend/:  .venv/bin/python ../docs/test-evidence/D4-tester/guard_attack.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from app.services.question_guard import may_share_answer  # noqa: E402

ADVERSARIAL = [
    # negation / modals / quantifiers / comparators (classes the developer lists as covered)
    ("negation", "Is the lessee liable for the damage?", "Is the lessee not liable for the damage?"),
    ("negation prefix", "Was the transfer valid?", "Was the transfer invalid?"),
    ("modal", "Must the buyer give notice?", "May the buyer give notice?"),
    ("quantifier", "Did every defendant appear?", "Did any defendant appear?"),
    ("comparator", "Is the fine more than 5000?", "Is the fine less than 5000?"),
    ("units", "Is the deposit 5 days of rent?", "Is the deposit 5 months of rent?"),
    ("date order", "Was the notice sent on 03/04/2020?", "Was the notice sent on 04/03/2020?"),
    ("currency", "Is the penalty Rs 500?", "Is the penalty $500?"),
    ("entities swapped", "Did Asha sue Bimal?", "Did Bimal sue Asha?"),
    ("entity case", "Did the tenant pay May rent?", "Did the tenant pay may rent?"),
    ("percent", "Is interest 5%?", "Is interest 5?"),
    ("tense", "Will the court decide?", "Did the court decide?"),
    # NEW: classes the guard's own text says it still cannot separate, or that I found
    ("superscript after NFKC: 10^2 vs 102", "Is the multiplier 10\u00b2?", "Is the multiplier 102?"),
    ("superscript after NFKC: 2^3 vs 23", "Is the cap 2\u00b3 lakh?", "Is the cap 23 lakh?"),
    ("minus before currency sign", "Is the balance -$500?", "Is the balance $500?"),
    ("minus before currency sign (rupee)", "Is the net -\u20b95000?", "Is the net \u20b95000?"),
    ("minus then paren", "Is the adjustment -(5)?", "Is the adjustment (5)?"),
    ("plural vs singular, same verb stem", "Which party owes the debts?", "Which parties owe the debt?"),
    ("articles: a vs the", "Can a court reopen the case?", "Can the court reopen the case?"),
    ("zero width inside word, other word", "Is the lessor entitled to rent?", "Is the lessee entitled to rent?"),
    ("different decimal vs thousands", "Is the fee 1,500?", "Is the fee 1.500?"),
    ("range vs two numbers", "Is the fine 5-10 rupees?", "Is the fine 5 10 rupees?"),
    ("symbol dropped: + sign", "Is the surcharge +5?", "Is the surcharge 5?"),
    ("emoji", "Is the order stayed? \u2705", "Is the order stayed? \u274c"),
    ("letter-for-digit lookalike", "Is the section 1O?", "Is the section 10?"),
    ("roman numeral", "Does Article II apply?", "Does Article III apply?"),
    ("one-letter clause label w/o brackets", "Does clause 12 a apply?", "Does clause 12 b apply?"),
    ("acronym lowercase", "Does the US court apply?", "Does the us court apply?"),
]

PARAPHRASE = [
    ("articles", "What does the judgment say about the interest?", "What does judgment say about interest?"),
    ("case", "what is the penalty for delay", "What is the penalty for delay?"),
    ("punctuation", "Who won the appeal?", "Who won the appeal"),
    ("plural", "What are the tenants' duties?", "What are the tenant duties?"),
    ("please", "Please list the claims", "List the claims"),
    ("whitespace", "What  is the   refund amount?", "What is the refund amount?"),
    ("hyphen", "What is the post-judgment interest?", "What is the post judgment interest?"),
    ("apostrophe", "What is the buyer\u2019s remedy?", "What is the buyer's remedy?"),
    ("thousands", "Is the fine 5,000 rupees?", "Is the fine 5000 rupees?"),
    ("synonym", "What compensation was awarded?", "What damages were awarded?"),
    ("word order", "What did the tribunal order about costs?", "About costs, what did the tribunal order?"),
    ("tell me", "Tell me the date of possession", "What is the date of possession?"),
    ("contraction", "Why didn't the builder deliver?", "Why did the builder not deliver?"),
    ("digits vs words", "Is the fine five thousand rupees?", "Is the fine 5000 rupees?"),
    ("verb form", "Who is liable to pay the refund?", "Who must pay the refund?"),
    ("passive", "Who filed the complaint?", "By whom was the complaint filed?"),
    ("extra word", "What is the refund amount?", "What is the total refund amount?"),
    ("abbreviation", "What does section 18 of RERA say?", "What does s. 18 of RERA say?"),
    ("spelling", "What is the judgement date?", "What is the judgment date?"),
    ("trailing words", "What was the final order?", "What was the final order, in short?"),
]


def main() -> None:
    embed = None
    try:
        import numpy as np

        from app.services.embeddings import embed_query

        def cos(a, b):
            va, vb = np.array(embed_query(a)), np.array(embed_query(b))
            return float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb)))
        embed = cos
    except Exception as exc:  # noqa: BLE001
        print("embedder not available:", type(exc).__name__)

    def run(title, pairs, adversarial):
        print(f"\n== {title} ({len(pairs)})")
        passed = reused = 0
        for cat, a, b in pairs:
            g = may_share_answer(a, b)
            c = embed(a, b) if embed else float("nan")
            r = g and c >= 0.95
            passed += g
            reused += r
            flag = ("WRONG-REUSE" if r else "guard-pass" if g else "ok") if adversarial else ("kept" if g else "rejected")
            print(f"{flag:12} cos={c:.4f} guard={g!s:5} [{cat}] {a!r} | {b!r}")
        print(f"guard passes {passed}/{len(pairs)}; passes AND cos>=0.95: {reused}/{len(pairs)}")
    run("ADVERSARIAL (different answers)", ADVERSARIAL, True)
    run("PARAPHRASE (same answer)", PARAPHRASE, False)


main()
