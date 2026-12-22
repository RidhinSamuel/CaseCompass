"""Retester R2: defects found while retesting D4..D7 (docs/REQUIREMENTS.md, T-R2-n). Each is a strict
expected failure: when the defect is fixed the test passes, pytest reports XPASS(strict) as a failure,
and the marker must be removed."""
import os
import time
from unittest import mock

import pytest

from app.services.rag import CONFLICT_ANSWER, check_answer
from eval.guard import SplitGuardError, check_split_allowed, write_lock
from tests.unit.test_d5_hygiene import USER_PATH

pytestmark = pytest.mark.unit


@pytest.mark.xfail(strict=True, reason="T-R2-1: the very first write_lock, if the .head write fails, "
                   "leaves a chained lock with no .head and every later check refuses")
def test_first_ever_write_interrupted_at_the_head_does_not_brick_the_guard(tmp_path):
    lock = tmp_path / "final_run.lock.json"
    real = os.replace

    def flaky(src, dst):
        if str(dst).endswith(".head"):
            raise OSError("disk full")
        return real(src, dst)

    with mock.patch("eval.guard.os.replace", flaky), pytest.raises(OSError):
        write_lock("test", "v4", lock)
    # the run of v4 is recorded in the lock; another variant must still be allowed, and the guard
    # must treat the missing head as an interrupted write (like the "one behind" case), not as tampering
    check_split_allowed("test", True, "v0", lock)
    with pytest.raises(SplitGuardError):
        check_split_allowed("test", True, "v4", lock)


@pytest.mark.xfail(strict=True, reason="T-R2-2: USER_PATH misses an upper-case Linux home name, a name "
                   "with a dot and /home/<name> at the end of a line")
@pytest.mark.parametrize("s", ["/home/Bob/x", "/home/bob.smith/x", "see /home/bob"])
def test_user_path_pattern_flags_more_linux_home_forms(s):
    assert USER_PATH.search(s)


@pytest.mark.xfail(strict=True, reason="T-R2-3: with a derivation word near every figure, check_answer is "
                   "quadratic in the number of figures (about 2.3 s at 40 KB)")
def test_check_answer_is_linear_with_a_derivation_word_next_to_each_figure():
    answer = ("total 1 + " * 4000) + "[1]"
    t0 = time.perf_counter()
    check_answer(answer, ["Fine Rs 3,500 and interest 9%."])
    assert time.perf_counter() - t0 < 1.0


@pytest.mark.xfail(strict=True, reason="T-R2-4: correct answers are replaced for forms the D7 date rules "
                   "do not read (two-digit year with a month name; one of two day/month-swapped numeric dates)")
@pytest.mark.parametrize("passage,answer", [
    ("Dated 12/03/20 and 31-Dec-99.", "Dated 31 December 1999 [1]."),
    ("The agreement is dated 12/03/2022.", "It is dated 12 Mar 22 [1]."),
    ("Dated 10/11/2020 and 11/10/2020.", "Dated 10/11/2020 [1]."),
])
def test_correct_date_forms_are_kept(passage, answer):
    assert check_answer(answer, [passage]) != CONFLICT_ANSWER


