"""D7 tester (independent): confirmed defects of the value-based `check_answer` and of the limiter
change, as strict xfail tests. Each flips to a failure when its defect is fixed, so the marker
must then be removed. Row numbers refer to docs/REQUIREMENTS.md (T-D7-n).
"""
import time

import pytest

from app.core import rate_limit
from app.core.rate_limit import SlidingWindowLimiter, hit_all
from app.services.rag import CONFLICT_ANSWER, check_answer
from tests.redis_support import DeadRedis, fake_client, gate_with

pytestmark = pytest.mark.unit


def _replaced(answer: str, passages: list[str]) -> bool:
    return check_answer(answer, passages) == CONFLICT_ANSWER


# --- T-D7-2: hit_all (search per-minute / per-day limits) ignores the in-process hits ---------
@pytest.mark.xfail(strict=True, reason="T-D7-2: hit_all passes no in-process hits to _LUA_ALL")
def test_hit_all_counts_hits_made_in_process_while_redis_was_skipped():
    client = fake_client()
    gate = gate_with(client)
    minute = SlidingWindowLimiter(5, 60, name="m", gate=gate)
    day = SlidingWindowLimiter(1000, 86400, name="d", gate=gate)
    gate.use_client(DeadRedis())  # breaker open: counted in process
    allowed = sum(hit_all([minute, day], "u") is None for _ in range(3))
    gate.use_client(client)  # Redis is back
    allowed += sum(hit_all([minute, day], "u") is None for _ in range(10))
    assert allowed == 5, f"limit 5 let {allowed} through"


# --- T-D7-3: derive words ("additional", "added", "address", "overall") open the sum guess ----
P_SUM = ["The fine was 12 rupees and costs were 30 rupees. The hearing was on 4 March 2020."]


@pytest.mark.xfail(strict=True, reason="T-D7-3: any answer containing 'additional' may state any sum")
@pytest.mark.parametrize("word", ["An additional", "The court added", "At the address, an", "Overall an"])
def test_a_common_word_does_not_license_an_invented_sum(word):
    assert _replaced(f"{word} fine of 42 rupees was imposed [1].", P_SUM)


# --- T-D7-4: a time conversion supports a figure in ANY time unit ----------------------------
@pytest.mark.xfail(strict=True, reason="T-D7-4: 2 years supports '24 days'; 2 weeks supports '14 months'")
@pytest.mark.parametrize("passage,answer", [
    ("The lease runs for 2 years.", "The lease runs for 24 days [1]."),
    ("Reply within 2 weeks.", "Reply within 14 months [1]."),
    ("The term is 12 months.", "The term is 1 week [1]."),
])
def test_time_conversion_needs_the_matching_unit(passage, answer):
    assert _replaced(answer, [passage])


# --- T-D7-5: quadratic whitespace backtracking in the number regex ---------------------------
@pytest.mark.xfail(strict=True, reason="T-D7-5: `\\s*-?\\s*` after a digit is O(n^2) on whitespace")
def test_whitespace_after_a_digit_is_linear():
    answer = "1" + " " * 12000 + "[1]"
    t0 = time.perf_counter()
    check_answer(answer, ["x 1 y"])
    assert time.perf_counter() - t0 < 0.5


# --- T-D7-6: common legal date forms are not parsed, so a correct answer is replaced ----------
@pytest.mark.xfail(strict=True, reason="T-D7-6: date forms not parsed")
@pytest.mark.parametrize("passage,answer", [
    ("This agreement is made this 12th day of March, 2020 at Chennai.", "It was made on 12 March 2020 [1]."),
    ("Executed on the 5th day of June 2019.", "It was executed on 5 June 2019 [1]."),
    ("In an order entered on August 21,1984, the court held.", "The order of August 21, 1984 held [1]."),
    ("Filed on 12-Mar-2020.", "Filed on 12 March 2020 [1]."),
    ("Dated 12/03/20.", "Dated 12 March 2020 [1]."),
])
def test_correct_answer_with_a_legal_date_form_is_kept(passage, answer):
    assert check_answer(answer, [passage]) == answer


# --- T-D7-7: a figure glued to letters is never read as a figure (the old check compared it) ---
@pytest.mark.xfail(strict=True, reason="T-D7-7: `(?<![\\w])` hides Rs18000, USD18000, x18%")
@pytest.mark.parametrize("answer", ["The fine is Rs18000 [1].", "The fine is USD18000 [1].", "Interest is a18% [1]."])
def test_a_wrong_figure_glued_to_letters_is_still_checked(answer):
    assert _replaced(answer, ["The fine is Rs 3,500. Interest 9%."])


# --- T-D7-8: reverse overshoot (documented limit): hits in Redis are unknown after the breaker opens
@pytest.mark.xfail(strict=True, reason="T-D7-8: in-process count starts empty when the breaker opens mid-window")
def test_breaker_opening_mid_window_does_not_reset_the_count():
    client = fake_client()
    gate = gate_with(client)
    lim = SlidingWindowLimiter(3, 60, name="x", gate=gate)
    allowed = sum(lim.hit("u") is None for _ in range(3))  # all three in Redis
    gate.use_client(DeadRedis())
    allowed += sum(lim.hit("u") is None for _ in range(3))  # counted in process from zero
    assert allowed == 3, f"limit 3 let {allowed} through"


# --- T-D7-9: compound durations and case citations replace a correct answer --------------------
@pytest.mark.xfail(strict=True, reason="T-D7-9: '2 years and 9 months' vs '33 months'; 363 S.E.2d 295")
@pytest.mark.parametrize("passage,answer", [
    ("a delay of 2 years and 9 months.", "a delay of 33 months [1]."),
    ("a delay of 33 months.", "a delay of 2 years and 9 months [1]."),
    ("WALTON v. DATRY. (363 SE2d 295)", "Walton v. Datry, 363 S.E.2d 295 [1]."),
    ("The term is 18 months.", "The term is 1.5 years [1]."),
])
def test_equivalent_forms_are_kept(passage, answer):
    assert check_answer(answer, [passage]) == answer


def test_module_is_the_one_under_test():
    assert hasattr(rate_limit, "_LUA_ALL")
