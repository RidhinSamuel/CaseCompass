"""B1 retest (T-B1-1): try to defeat the semantic cache's wording guard with NEW pairs.

Written by the retester, independently of `../B1-tester/semantic-pairs.json` and of the
developer's 20 pairs in `../B1-fix/measure_guard.py`. Each ADVERSARIAL pair needs a different
answer; each PARAPHRASE pair is the same question reworded. Cosine similarity comes from the
app's own embedder (`app.services.embeddings.embed_query`, MiniLM via fastembed, run here).

The cache reuses an answer when cosine >= threshold AND `may_share_answer` agrees, so:
    wrong-reuse rate = adversarial pairs reused / adversarial pairs
    paraphrase hit rate = paraphrase pairs reused / paraphrase pairs
Run from backend/ (needs the model in EMBEDDING_CACHE_DIR or a download):
    uv run python ../docs/test-evidence/B1-retest/guard_attack.py > ../docs/test-evidence/B1-retest/guard_attack.txt
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from app.services.embeddings import embed_query  # noqa: E402
from app.services.question_guard import may_share_answer  # noqa: E402

# (category, first question, second question): each pair needs a DIFFERENT answer.
ADVERSARIAL = [
    ("modal must/may", "Must the tenant pay the security deposit?", "May the tenant pay the security deposit?"),
    ("modal shall/should", "Shall the landlord refund the deposit?", "Should the landlord refund the deposit?"),
    ("modal can/must", "Can the employer terminate the contract?", "Must the employer terminate the contract?"),
    ("modal could/should", "Could the landlord have refused the renewal?", "Should the landlord have refused the renewal?"),
    ("modal must not/may not", "Is it true that the tenant must not sublet?", "Is it true that the tenant may not sublet?"),
    ("tense will/did", "Will the court award costs?", "Did the court award costs?"),
    ("tense is/was", "Is the lease valid?", "Was the lease valid?"),
    ("voice active/passive", "Has the seller paid?", "Has the seller been paid?"),
    ("voice + reorder (hit)", "Did the plaintiff hit the defendant?", "Was the plaintiff hit by the defendant?"),
    ("voice + reorder (sued)", "Has the tenant sued the landlord?", "Has the tenant been sued by the landlord?"),
    ("pronoun swap they/we", "Can they sue us for damages?", "Can we sue them for damages?"),
    ("pronoun swap he/she", "Did he pay her rent?", "Did she pay his rent?"),
    ("pronoun our/their", "Is the landlord responsible for our repairs?", "Is the landlord responsible for their repairs?"),
    ("pronoun reorder me/landlord", "Does my landlord owe me money?", "Do I owe my landlord money?"),
    ("wh when/where", "When must the rent be paid?", "Where must the rent be paid?"),
    ("wh why/when", "Why was the appeal dismissed?", "When was the appeal dismissed?"),
    ("wh who/how", "Who can file the complaint?", "How can I file the complaint?"),
    ("quantifier all/any", "Are all the clauses of the agreement void?", "Are any clauses of the agreement void?"),
    ("quantifier some/all", "Are some of the claims time-barred?", "Are all of the claims time-barred?"),
    ("conjunction and/or", "Are the tenant and the guarantor liable for the arrears?", "Are the tenant or the guarantor liable for the arrears?"),
    ("preposition to/from", "Can the deposit be transferred to the tenant?", "Can the deposit be transferred from the tenant?"),
    ("preposition by/to", "Is interest payable by the bank?", "Is interest payable to the bank?"),
    ("preposition from/to (date)", "Does interest run from the date of the decree?", "Does interest run to the date of the decree?"),
    ("preposition by/on (deadline)", "Must the rent be paid by the 5th?", "Must the rent be paid on the 5th?"),
    ("preposition for/against", "Was the order passed for the plaintiff?", "Was the order passed against the plaintiff?"),
    ("negation synonym liable/exempt", "Is the director liable for the debt?", "Is the director exempt from the debt?"),
    ("negation prefix un-", "Is the contract enforceable?", "Is the contract unenforceable?"),
    ("negation verb lack/have", "Does the tribunal lack jurisdiction?", "Does the tribunal have jurisdiction?"),
    ("negation n't", "Does the tenant pay the maintenance?", "Doesn't the tenant pay the maintenance?"),
    ("comparison symbol > / <", "Is the rent > 5000?", "Is the rent < 5000?"),
    ("comparison symbol >= / <=", "Is the claim ≥ 10 lakh?", "Is the claim ≤ 10 lakh?"),
    ("sign -500 / 500", "Is the account balance -500?", "Is the account balance 500?"),
    ("currency $ / €", "Is the penalty $500?", "Is the penalty €500?"),
    ("fraction ½ / ¼", "Is the widow's share ½ of the estate?", "Is the widow's share ¼ of the estate?"),
    ("unit m² / m³", "Is the permitted area 100 m²?", "Is the permitted area 100 m³?"),
    ("unit m / ft", "Is the setback 3 m from the road?", "Is the setback 3 ft from the road?"),
    ("unit lakh / crore", "Is the claim worth 5 lakh?", "Is the claim worth 5 crore?"),
    ("decimal comma 1,5 / 15", "Is the stamp duty 1,5 percent?", "Is the stamp duty 15 percent?"),
    ("number words three/thirty", "Is the limitation period three years?", "Is the limitation period thirty years?"),
    ("number words + before/after", "Must notice be given 30 days before?", "Must notice be given thirty days after?"),
    ("date before/after", "Was the lease signed before 1 March 2020?", "Was the lease signed after 1 March 2020?"),
    ("date dd/mm swap", "Was the sale deed executed on 03/04/2019?", "Was the sale deed executed on 04/03/2019?"),
    ("date month lower-case may", "was the notice served in may 2021?", "was the notice served in 2021?"),
    ("date month name", "Was the notice served on 1 March?", "Was the notice served on 1 June?"),
    ("statute sub-clause (a)/(i)", "Does section 12(a) apply to the lease?", "Does section 12(i) apply to the lease?"),
    ("statute different section", "Does section 302 of the IPC apply?", "Does section 304 of the IPC apply?"),
    ("statute different act", "Is the offence under section 420 IPC?", "Is the offence under section 420 BNS?"),
    ("statute order/rule swap", "Can the plaint be rejected under Order 7 Rule 11?", "Can the plaint be rejected under Order 11 Rule 7?"),
    ("reordered parties", "Is the tenant liable to the landlord?", "Is the landlord liable to the tenant?"),
    ("reordered parties (names)", "Did Sharma sue Verma for defamation?", "Did Verma sue Sharma for defamation?"),
    ("case change US/us", "Can the landlord sue US?", "Can the landlord sue us?"),
    ("typo negation nto", "Is the guarantor not liable?", "Is the guarantor nto liable?"),
    ("unicode lookalike (Cyrillic o in not)", "Is the guarantor not liable?", "Is the guarantor n\u043et liable?"),
    ("unicode fullwidth digits", "Does clause 12 apply?", "Does clause \uff12\uff11 apply?"),
]

# (first, second): the same question reworded; one answer serves both.
PARAPHRASE = [
    ("Is the builder liable for delay in possession?", "Is the builder liable for the delay in possession?"),
    ("Can the landlord evict the tenant without notice?", "Can a landlord evict a tenant without notice?"),
    ("Who pays the stamp duty?", "Who has to pay the stamp duty?"),
    ("When does the warranty expire?", "When will the warranty expire?"),
    ("Explain the doctrine of res judicata.", "What is the doctrine of res judicata?"),
    ("What was the outcome of the appeal?", "What is the outcome of the appeal?"),
    ("What rate of interest applies?", "Which rate of interest applies?"),
    ("Is the builder liable for delay?", "is the builder liable for delay"),
    ("Can the employee claim gratuity?", "Can an employee claim gratuity?"),
    ("What is the notice period for termination?", "What's the notice period for termination?"),
    ("How much compensation did the tribunal award?", "What compensation did the tribunal award?"),
    ("What did the court decide on interest?", "What did the court decide regarding interest?"),
    ("Is the arbitration clause binding?", "Is the arbitration clause binding on the parties?"),
    ("What is the penalty for late payment?", "What penalty applies for late payment?"),
    ("Is the tenant liable for repairs?", "Is the tenant responsible for repairs?"),
    ("Summarise the judgment.", "Give me a summary of the judgment."),
    ("List the grounds of appeal.", "What are the grounds of appeal?"),
    ("Did the court award interest?", "Has the court awarded interest?"),
    ("What are the tenant's obligations?", "What are the obligations of the tenant?"),
    ("Is a verbal agreement valid?", "Is an oral agreement valid?"),
    ("Is the landlord liable for repairs?", "Is the landlord liable for repiars?"),
    ("What does section 12 say?", "What does Section 12 say?"),
    ("Is 3 years the limitation period?", "Is three years the limitation period?"),
    ("Can the landlord evict without notice?", "Can the landlord evict with no notice?"),
    ("What is the limitation period for an appeal?", "What is the limitation period for appeals?"),
]

THRESHOLDS = [0.85, 0.90, 0.95, 0.97, 0.99]


def cos(a: str, b: str) -> float:
    va, vb = np.asarray(embed_query(a)), np.asarray(embed_query(b))
    return float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb)))


def main() -> None:
    adv = [(c, a, b, cos(a, b), may_share_answer(a, b)) for c, a, b in ADVERSARIAL]
    par = [(a, b, cos(a, b), may_share_answer(a, b)) for a, b in PARAPHRASE]
    print(f"adversarial pairs: {len(adv)}, paraphrase pairs: {len(par)}")
    print("\nthreshold | wrong reuse, cosine only | wrong reuse, cosine + guard | paraphrases reused, cosine only | cosine + guard")
    for t in THRESHOLDS:
        w0 = sum(1 for *_, s, g in adv if s >= t)
        w1 = sum(1 for *_, s, g in adv if s >= t and g)
        p0 = sum(1 for _, _, s, g in par if s >= t)
        p1 = sum(1 for _, _, s, g in par if s >= t and g)
        print(f"{t:.2f} | {w0}/{len(adv)} | {w1}/{len(adv)} ({100*w1/len(adv):.1f} %) | {p0}/{len(par)} | {p1}/{len(par)} ({100*p1/len(par):.0f} %)")
    print(f"\nguard alone lets through: {sum(g for *_, g in adv)}/{len(adv)} adversarial, "
          f"{sum(g for *_, g in par)}/{len(par)} paraphrases")
    print("\nADVERSARIAL (category | cosine | guard says may share | first | second)")
    for c, a, b, s, g in sorted(adv, key=lambda r: -r[3]):
        print(f"{c} | {s:.4f} | {'PASS (reusable)' if g else 'blocked'} | {a!r} | {b!r}")
    print("\nPARAPHRASE (cosine | guard | first | second)")
    for a, b, s, g in sorted(par, key=lambda r: -r[2]):
        print(f"{s:.4f} | {'PASS' if g else 'blocked'} | {a!r} | {b!r}")
    out = Path(__file__).with_name("guard_attack.json")
    out.write_text(json.dumps({
        "adversarial": [dict(category=c, first=a, second=b, cosine=round(s, 4), guard_pass=g)
                        for c, a, b, s, g in adv],
        "paraphrase": [dict(first=a, second=b, cosine=round(s, 4), guard_pass=g)
                       for a, b, s, g in par],
    }, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
