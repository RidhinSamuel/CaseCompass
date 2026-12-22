"""Independent tester, batch D4: tries to break the D4 fixes. Confirmed defects are
`xfail(strict=True)` with their T-D4 id (docs/REQUIREMENTS.md), so the test turns red once the
defect is fixed and the marker has to be removed."""
import time

import pytest

from app.core.keyed_lock import InflightCounter
from app.schemas.document import clean_case_id
from app.services.question_guard import may_share_answer
from tests.redis_support import fake_client, gate_with


def _counter(ttl: float = 1.0):
    gate = gate_with(fake_client())
    return InflightCounter("tester", ttl_seconds=ttl, gate=gate), gate


# --- T-D4-1: the shared in-flight count of an IP never heals while that IP keeps trying -------

@pytest.mark.xfail(strict=True, reason="T-D4-1: every enter() refreshes the key's TTL, so the "
                   "count of a crashed attempt never expires while the IP keeps logging in")
def test_a_leaked_inflight_count_expires_even_while_the_ip_keeps_trying():
    counter, _gate = _counter(ttl=1.0)
    counter.enter("ip")  # an attempt whose process was killed: never left
    for _ in range(3):  # a legitimate user retrying every 0.5 s for 1.5 s (> the 1 s TTL)
        time.sleep(0.5)
        with counter.running("ip"):
            pass
    time.sleep(0.3)
    with counter.running("ip") as running:
        assert running == 1, f"the dead attempt is still counted: {running} running"


@pytest.mark.xfail(strict=True, reason="T-D4-1: a leave() lost to a Redis blip leaves the shared "
                   "count raised for a whole TTL, refreshed by every later attempt")
def test_a_leave_lost_to_a_redis_blip_does_not_leave_the_ip_one_attempt_heavier():
    counter, gate = _counter(ttl=60.0)
    counter.enter("ip")
    gate.trip()  # Redis slow or down for a moment: the DECR below is refused
    counter.leave("ip")
    gate.use_client(gate._client)  # Redis is back
    with counter.running("ip") as running:
        assert running == 1


def test_eight_leaked_attempts_refuse_the_first_login_of_the_ip():
    """Not an xfail: documents the effect. With limit 5 + margin 3, 7 leaked attempts plus the
    new one make `running - 1 == 7`; one more leak and the first login is refused (429)."""
    counter, _gate = _counter(ttl=60.0)
    for _ in range(8):
        counter.enter("ip")  # 8 attempts whose worker was killed
    with counter.running("ip") as running:
        assert running - 1 >= 5 + 3  # the check in routes/auth.py login() would answer 429


# --- T-D4-2: the wording guard still passes pairs that need different answers -----------------

BYPASS_PAIRS = [
    ("superscript folded into the number", "Is the multiplier 10\u00b2?", "Is the multiplier 102?"),
    ("superscript folded into the number (2)", "Is the cap 2\u00b3 lakh?", "Is the cap 23 lakh?"),
    ("minus before a currency sign", "Is the balance -$500?", "Is the balance $500?"),
    ("minus before a rupee sign", "Is the net -\u20b95000?", "Is the net \u20b95000?"),
    ("minus before a bracket", "Is the adjustment -(5)?", "Is the adjustment (5)?"),
    ("one party / several parties", "Which party owes the debts?", "Which parties owe the debt?"),
]


@pytest.mark.parametrize("why,first,second", BYPASS_PAIRS, ids=[p[0] for p in BYPASS_PAIRS])
@pytest.mark.xfail(strict=True, reason="T-D4-2: the guard compares tokens after NFKC and drops "
                   "a minus that is not directly before a digit")
def test_guard_refuses_pairs_that_need_different_answers(why, first, second):
    assert may_share_answer(first, second) is False


# --- T-D4-3: invisible characters that are not whitespace or category Cf -----------------------

@pytest.mark.parametrize("ch", ["\u3164", "\u115f", "\u1160", "\u2800", "\u034f", "\ufe0f",
                                "\u17b4", "\u17b5", "\u180b", "\uffa0"])
@pytest.mark.xfail(strict=True, reason="T-D4-3: fillers and variation selectors show nothing but "
                   "are neither whitespace nor Cf, so they become a case with an empty title")
def test_a_case_id_of_one_filler_character_is_no_case(ch):
    assert clean_case_id(ch) is None
