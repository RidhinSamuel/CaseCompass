"""D7 live check (T-R1-1): ordinary numeric questions are not replaced by `check_answer`.

One document that writes its figures in several forms (number words, Indian grouping, lakh,
dotted and long dates, a section such as 14.2(b)); ten questions that tempt the model to write
the value differently from the passage. Pass: the answer is neither the "could not verify" nor
the "could not find" sentence. 10 provider calls. Run with `-m live` (see test_live_gemini.py).
"""
import os

import pytest

from app.services import rag
from tests.live.test_live_gemini import _ingest

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="Set GEMINI_API_KEY to run live tests."),
    pytest.mark.skipif(os.getenv("RUN_FUNCTIONAL_TESTS") != "1", reason="needs Postgres"),
]

DOC = (
    "Meera Raghavan v Coastline Builders. The builder agreed on 1 March 2020 to hand over possession "
    "within six months. The agreed price was Rs 45,00,000, of which Rs 3,50,000 was a parking charge. "
    "The court set the parking charge aside. Judgment was delivered on 12.03.2022 by a bench of three "
    "judges. The builder shall pay interest at nine percent per annum from 26 September 2020 until "
    "the possession offer. The warranty on the structure runs for two years from possession. Section "
    "14.2(b) of the agreement governs the rent review. The court also awarded costs of $143,120.00 "
    "to the buyer. The builder had earlier paid Rs 2,00,000 as booking amount and Rs 1,50,000 as "
    "advance."
)
QUESTIONS = [
    "How long did the builder have to hand over possession?",
    "What rate of interest must the builder pay?",
    "What was the agreed price of the flat?",
    "What parking charge did the court set aside?",
    "From which date does interest run?",
    "On what date did the court deliver judgment?",
    "How many judges decided the case?",
    "For how many months does the structural warranty run?",
    "Which section governs the rent review?",
    "What total did the builder pay as booking amount and advance together?",
]


@pytest.mark.parametrize("question", QUESTIONS)
def test_numeric_question_is_not_replaced(db, users, monkeypatch, question):
    from app.core.rate_limit import SlidingWindowLimiter

    monkeypatch.setattr(rag, "llm_limiter", SlidingWindowLimiter(0, 60, name="llm-live"))
    user = users()
    _ingest(db, user, "judgment", DOC)
    answer = rag.answer_question(db, user_id=user, query=question, top_k=5).answer
    print(f"[{question}] ANSWER:", answer)
    assert answer not in (rag.CONFLICT_ANSWER, rag.NOT_FOUND_ANSWER), answer
