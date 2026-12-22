"""D4 / T-B1-10: one test group per bypass class of the wording guard. The pairs differ only in
what the old stop-word list dropped; each needs a different answer, so none may be shared."""
import pytest

from app.services.question_guard import may_share_answer

pytestmark = pytest.mark.unit

DIFFERENT = {
    "modal verb": [("Must the tenant pay?", "May the tenant pay?"),
                   ("Should the court award costs?", "Could the court award costs?")],
    "preposition": [("Is interest payable by the bank?", "Is interest payable to the bank?"),
                    ("Is the notice valid from 1 May?", "Is the notice valid until 1 May?")],
    "conjunction": [("Are the tenant and the guarantor liable?", "Are the tenant or the guarantor liable?"),
                    ("Is X liable if Y paid?", "Is X liable but Y paid?")],
    "quantifier": [("Are some claims time-barred?", "Are all claims time-barred?"),
                   ("Is any claim time-barred?", "Is every claim time-barred?")],
    "pronoun": [("Did he pay her rent?", "Did she pay his rent?"),
                ("Did they pay us?", "Did we pay them?")],
    "wh-word": [("Why was the appeal dismissed?", "When was the appeal dismissed?"),
                ("Who filed the appeal?", "Whom did the appeal name?")],
    "tense auxiliary": [("Is the builder liable?", "Was the builder liable?"),
                        ("Will the court decide?", "Did the court decide?")],
    "voice": [("Has the tenant sued the landlord?", "Has the tenant been sued by the landlord?")],
    "comparison sign": [("Is the rent > 5000?", "Is the rent < 5000?"),
                        ("Is the rent >= 5000?", "Is the rent > 5000?"),
                        ("Is the fine ≥ 100?", "Is the fine ≤ 100?")],
    "minus sign": [("Is the balance -500?", "Is the balance 500?"),
                   ("Is the balance \u2212500?", "Is the balance +500?")],
    "currency symbol": [("Is the fee $500?", "Is the fee €500?"),
                        ("Is the fee ₹500?", "Is the fee 500?"),
                        ("Is the fee £500?", "Is the fee $500?")],
    "percent sign": [("Is the interest 9%?", "Is the interest 9?")],
    "fraction": [("Is the share ½ of the estate?", "Is the share ¼ of the estate?"),
                 ("Is the share 1/2 of the estate?", "Is the share 1/4 of the estate?")],
    "superscript": [("Is the area 10 m² ?", "Is the area 10 m³ ?")],
    "sub-clause letter": [("Does section 12(a) apply?", "Does section 12(i) apply?"),
                          ("Does 12(A) apply?", "Does 12(a) apply?"),
                          ("Does 12(a) apply?", "Does 12 apply?")],
    "slash": [("Is it and/or clause 4?", "Is it and or clause 4?")],
    "decimal comma": [("Is the stamp duty 1,5 percent?", "Is the stamp duty 15 percent?")],
    "extra word": [("was the notice served in may 2021?", "was the notice served in 2021?")],
}


@pytest.mark.parametrize(
    ("kind", "first", "second"),
    [(k, a, b) for k, pairs in DIFFERENT.items() for a, b in pairs],
    ids=lambda v: v if isinstance(v, str) and len(v) < 25 else None,
)
def test_each_bypass_class_is_refused(kind, first, second):
    assert may_share_answer(first, second) is False
    assert may_share_answer(second, first) is False


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("What is the limitation period?", "what is the limitation period"),
        ("What is the limitation period?", "What is the  limitation period ?"),
        ("What is the limitation period?", "What is limitation period?"),  # article
        ("Which claims did the commission accept?", "Which claim did the commission accept?"),
        ("Is the claim time-barred?", "Is the claim time barred?"),
        ("What is due for flat 5,000?", "What is due for flat 5000?"),
        ("Isn't the builder liable?", "Isn\u2019t the builder liable?"),
        ("Does 12(a) apply?", "does 12(a) apply"),
    ],
)
def test_harmless_differences_still_share_an_answer(first, second):
    assert may_share_answer(first, second) is True


def test_a_month_is_not_the_modal_verb():
    assert may_share_answer("Was the notice served in May?", "Was the notice served in may?") is False
