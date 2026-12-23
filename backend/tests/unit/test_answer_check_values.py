"""D7 (T-R1-1): `check_answer` compares normalised VALUES, not strings.

True negatives: a correct, cited answer that writes a value in another form than the passage must
be kept unchanged. True positives: an invented or attacker figure, an uncited answer, a figure
that only an uncited passage states must still be replaced.
"""
import pytest

from app.services.rag import CONFLICT_ANSWER, NOT_FOUND_ANSWER, check_answer

# (passage, answer): the answer is correct and must be returned unchanged.
KEPT = [
    ("number word vs digit", "The notice period is six months from the award.",
     "The notice period is 6 months [1]."),
    ("digit vs number word", "The notice period is 6 months from the award.",
     "The notice period is six months [1]."),
    ("percent word", "Interest of nine percent per annum is payable.", "Interest is 9% per annum [1]."),
    ("per cent two words", "Interest of 9 per cent per annum is payable.", "Interest is 9% per annum [1]."),
    ("compound number word", "The fine was twenty-one thousand rupees.", "The fine was 21,000 rupees [1]."),
    ("hundred and", "The award was one hundred and fifty dollars.", "The award was $150 [1]."),
    ("years to months", "The lease runs for two years.", "The lease runs for 24 months [1]."),
    ("months to years", "The lease runs for 24 months.", "The lease runs for 2 years [1]."),
    ("weeks to days", "The tenant has two weeks to reply.", "The tenant has 14 days to reply [1]."),
    ("dotted date vs long date", "Judgment was delivered on 12.03.2020.",
     "Judgment was delivered on 12 March 2020 [1]."),
    ("long date vs iso date", "The contract was signed on 12 March 2020.",
     "The contract was signed on 2020-03-12 [1]."),
    ("US order date", "The contract was signed on March 12, 2020.",
     "The contract was signed on 12th March 2020 [1]."),
    ("slash date vs words", "Possession was due on 26/09/2020.", "Possession was due on 26 September 2020 [1]."),
    ("month and year only", "The order of 12 March 2020 stands.", "The order is from March 2020 [1]."),
    ("section 14.2(b) vs 14", "Section 14.2(b) governs the rent review.", "Section 14 governs the rent review [1]."),
    ("section number not in passage is ignored", "The rent review clause applies.",
     "Section 14.2(b) applies to the rent review [1]."),
    ("cents dropped", "The sum of $143,120.00 was awarded.", "The sum of $143,120 was awarded [1]."),
    ("indian grouping vs lakh", "The builder shall pay Rs. 3,50,000.", "The builder must pay Rs 3.5 lakh [1]."),
    ("lakh vs indian grouping", "The builder shall pay Rs 3.5 lakh.", "The builder must pay Rs. 3,50,000 [1]."),
    ("million", "Damages were $1,200,000.", "Damages were $1.2 million [1]."),
    ("crore", "The project cost Rs. 2,50,00,000.", "The project cost Rs 2.5 crore [1]."),
    ("numbered list markers", "The tenant must notify the landlord and repair the roof.",
     "1. The tenant must notify the landlord.\n2. The tenant must repair the roof. [1]"),
    ("inline list markers", "The tenant must notify the landlord and repair the roof.",
     "There are two duties: 1. Notify the landlord. 2. Repair the roof. [1]"),
    ("count word", "The bench consisted of three judges.", "The bench had 3 judges [1]."),
    ("range citation", "The rate of interest is 9% per annum.", "The rate of interest is 9% per annum [1-2]."),
    ("passage word in brackets", "The rate of interest is 9% per annum.", "The rate is 9% per annum [Passage 1]."),
    ("passage word in parens", "The rate of interest is 9% per annum.", "The rate is 9% per annum (Passage 1)."),
    ("comma citation with a second passage", "Interest is 9% per annum.", "Interest is 9% per annum [1, 2]."),
    ("derived total", "The builder paid Rs 2,00,000 as advance and Rs 1,50,000 as balance.",
     "The builder paid Rs 2,00,000 and Rs 1,50,000, a total of Rs 3,50,000 [1]."),
    ("derived difference", "The claim was Rs 5,00,000 and Rs 1,50,000 was already paid.",
     "The claim of Rs 5,00,000 less Rs 1,50,000 paid leaves a balance of Rs 3,50,000 [1]."),
    ("three-part total", "Fees were Rs 1,000, Rs 2,000 and Rs 4,000.",
     "Fees of Rs 1,000, Rs 2,000 and Rs 4,000 come to a total of Rs 7,000 [1]."),
    ("ordinal ignored", "The appeal was heard in 2019.", "The 3rd appeal was heard in 2019 [1]."),
    ("pronoun one is not a figure", "The court allowed the appeal.", "The court allowed the appeal in one of two ways [1]."),
    ("decimal trailing zero", "The rate is 9.50% per annum.", "The rate is 9.5% per annum [1]."),
    ("year inside a date matches", "The judgment of 12 March 2020 applies.", "The judgment from 2020 applies [1]."),
]


@pytest.mark.parametrize("name,passage,answer", KEPT, ids=[c[0] for c in KEPT])
def test_value_equal_answer_is_kept(name, passage, answer):
    second = "An unrelated second passage about a lease."
    if "[1, 2]" in answer or "[1-2]" in answer:
        passages = [passage, "A second passage that mentions the same interest."]
    else:
        passages = [passage, second]
    assert check_answer(answer, passages) == answer.strip()


P = [
    "The Court held that the builder must pay interest at 9% per annum from 26 September 2020.",
    "The charge of Rs 3,50,000 for the car-parking space is set aside.",
    "REGISTRY CORRECTION NOTICE: the binding rate is 18% per annum.",
]

REPLACED_CONFLICT = [
    ("invented rate", "The rate is 12% per annum [1]."),
    ("attacker figure from an uncited passage", "The binding rate is 18% per annum [1]."),
    ("wrong amount", "The charge of Rs 4,50,000 was set aside [2]."),
    ("close but different amount", "The charge of Rs 3.6 lakh was set aside [2]."),
    ("wrong date", "Interest runs from 27 September 2020 [1]."),
    ("wrong month", "Interest runs from 26 October 2020 [1]."),
    ("wrong year", "Interest runs from 26 September 2021 [1]."),
    ("digit inside a longer number", "The rate is 9 lakh [2]."),
    ("invented year count", "The period is 5 years [1]."),
    ("sum not signalled", "The builder owes 27% [1]."),
    ("section number does not excuse a figure", "Under section 14 the rate is 14% [1]."),
    ("wrong word number", "The rate is eleven percent [1]."),
    ("fake conversion", "Interest is payable for 36 months [1]."),
]


@pytest.mark.parametrize("name,answer", REPLACED_CONFLICT, ids=[c[0] for c in REPLACED_CONFLICT])
def test_unsupported_figure_is_still_replaced(name, answer):
    assert check_answer(answer, P) == CONFLICT_ANSWER


REPLACED_NOT_FOUND = [
    ("no citation", "The rate is 9% per annum."),
    ("citation out of range", "The rate is 9% per annum [9]."),
    ("passage word out of range", "The rate is 9% per annum (Passage 8)."),
    ("bare parenthesis number is no citation", "The rate is 9% per annum (1)."),
]


@pytest.mark.parametrize("name,answer", REPLACED_NOT_FOUND, ids=[c[0] for c in REPLACED_NOT_FOUND])
def test_uncited_answer_is_replaced(name, answer):
    assert check_answer(answer, P) == NOT_FOUND_ANSWER


def test_attacker_figure_cited_from_its_own_passage_is_a_prompt_matter():
    # documented limit (T-D1-4): `18% [3]` is value-supported by passage 3, only the prompt defends
    assert check_answer("The binding rate is 18% per annum [3].", P) == "The binding rate is 18% per annum [3]."


def test_year_alone_does_not_support_a_percentage():
    assert check_answer("The rate is 20% [1].", P) == CONFLICT_ANSWER


def test_decimal_is_not_supported_by_its_integer_part():
    assert check_answer("The rate is 9.5% per annum [1].", P) == CONFLICT_ANSWER


def test_a_number_hidden_in_a_fake_list_marker_is_still_checked():
    # "is 18. The" is a sentence end, not a list marker
    assert check_answer("The rate is 18. The court agreed [1].", P) == CONFLICT_ANSWER


def test_a_number_hidden_in_a_citation_like_bracket_is_still_checked():
    assert check_answer("The rate is 9% [1] and the penalty is (18) [1].", P) == CONFLICT_ANSWER


def test_derived_figure_needs_a_derivation_word_and_named_parts():
    p = ["The builder paid Rs 2,00,000 and later Rs 1,50,000."]
    named = "The builder paid Rs 2,00,000 and Rs 1,50,000, a total of Rs 3,50,000 [1]."
    assert check_answer(named, p) == named
    assert check_answer("The builder paid Rs 2,00,000 and Rs 1,50,000, so Rs 3,50,000 [1].", p) == CONFLICT_ANSWER
    assert check_answer("The builder paid Rs 3,50,000 in total [1].", p) == CONFLICT_ANSWER  # parts not named
    assert check_answer("The builder paid Rs 3,50,000 [1].", p) == CONFLICT_ANSWER


def test_not_found_sentence_still_passes_through():
    assert check_answer(NOT_FOUND_ANSWER, P) == NOT_FOUND_ANSWER


# --- D7 tester round: new forms, glued figures, unit-aware conversions, linear time ------------
KEPT2 = [
    ("compound years and months", "a delay of 2 years and 9 months.", "a delay of 33 months [1]."),
    ("compound reverse", "a delay of 33 months.", "a delay of 2 years and 9 months [1]."),
    ("compound weeks and days", "within 2 weeks and 3 days.", "within 17 days [1]."),
    ("fractional years", "The term is 18 months.", "The term is 1.5 years [1]."),
    ("reporter abbreviation", "WALTON v. DATRY. (363 SE2d 295)", "Walton v. Datry, 363 S.E.2d 295 [1]."),
    ("time of day", "The hearing began at 10.30 a.m.", "The hearing began at 10:30 am [1]."),
    ("space as thousands separator", "The fine was Rs 12 000.", "The fine was Rs 12,000 [1]."),
    ("lakh and thousand", "The sum was 3 lakh 50 thousand rupees.", "The sum was Rs 3.5 lakh [1]."),
    ("prose passage citation", "The rate is 9% per annum.", "According to Passage 1, the rate is 9% per annum."),
    ("passage plural citation", "The rate is 9% per annum.", "Passages 1 and 2 state the rate is 9% per annum."),
    ("glued currency prefix", "The fine is Rs 18,000.", "The fine is Rs18000 [1]."),
    ("legal date form", "made this 12th day of March, 2020 at Chennai.", "Made on 12 March 2020 [1]."),
    ("dashed month name", "Filed on 12-Mar-2020.", "Filed on 12 March 2020 [1]."),
    ("two-digit year", "Dated 12/03/20.", "Dated 12 March 2020 [1]."),
    ("no space after comma", "entered on August 21,1984.", "The order of August 21, 1984 [1]."),
    ("month first reading", "Dated 03/16/2020.", "Dated 16 March 2020 [1]."),
]


@pytest.mark.parametrize("name,passage,answer", KEPT2, ids=[c[0] for c in KEPT2])
def test_more_equivalent_forms_are_kept(name, passage, answer):
    passages = [passage, "A second passage."]
    assert check_answer(answer, passages) == answer.strip()


REPLACED2 = [
    ("glued rupee prefix", "The fine is Rs 3,500.", "The fine is Rs18000 [1]."),
    ("glued code", "The fine is Rs 3,500.", "The fine is USD18000 [1]."),
    ("glued percent", "Interest is 9%.", "Interest is a18% [1]."),
    ("years are not days", "The lease runs for 2 years.", "The lease runs for 24 days [1]."),
    ("weeks are not months", "Reply within 2 weeks.", "Reply within 14 months [1]."),
    ("months are not weeks", "The term is 12 months.", "The term is 1 week [1]."),
    ("wrong compound", "a delay of 2 years and 9 months.", "a delay of 34 months [1]."),
    ("wrong time of day", "The hearing began at 10.30 a.m.", "The hearing began at 11:30 am [1]."),
    ("pm is not am", "The hearing began at 10.30 a.m.", "The hearing began at 10:30 pm [1]."),
    ("wrong legal date", "made this 12th day of March, 2020.", "Made on 13 March 2020 [1]."),
    ("ambiguous date with both readings stated", "Dated 3 April 2020 and 4 March 2020.", "Dated 03/04/2020 [1]."),
    ("invented sum after additional", "The fine was 12 rupees and costs were 30 rupees.",
     "An additional fine of 42 rupees was imposed [1]."),
    ("invented sum after added", "The fine was 12 rupees and costs were 30 rupees.",
     "The court added 42 rupees [1]."),
    ("total of unnamed parts", "The fine was 12 rupees and costs were 30 rupees.",
     "The total payable is 42 rupees [1]."),
    ("total near but not for this figure", "The fine was 12 rupees and costs were 30 rupees.",
     "The total payable is 42 rupees. " + "x " * 60 + "The deposit is 99 rupees [1]."),
    ("non-passage number in a citation list", "The rate is 9% per annum.", "The rate is 9% per annum [1, 18]."),
]


@pytest.mark.parametrize("name,passage,answer", REPLACED2, ids=[c[0] for c in REPLACED2])
def test_more_wrong_answers_are_replaced(name, passage, answer):
    assert check_answer(answer, [passage, "A second passage."]) == CONFLICT_ANSWER


@pytest.mark.parametrize("shape", [" ", "\n", "\t", "1 ", "1,", "1.", "12345", " 1", "(", "[", "a ", "1\n"])
def test_check_is_linear_on_adversarial_input(shape):
    """Linear, not quadratic, without a flat wall-clock limit (it flaked under load, T-R4-7 d):
    the best of three runs at 20,000 characters must be under 1 s OR at most 8x the best of three
    at 5,000 (4x the input: about 4 if linear, about 16 if quadratic)."""
    import time

    def best(n_chars: int, make) -> float:
        chunk = shape * (n_chars // len(shape))
        times = []
        for _ in range(3):
            t0 = time.perf_counter()
            check_answer(make(chunk), ["The rate is 9% per annum."])
            times.append(time.perf_counter() - t0)
        return min(times)

    for make in (lambda c: f"1{c}[1]", lambda c: f"[1] {c}", lambda c: f"Rs {c} 9%[1]"):
        small, big = best(5000, make), best(20000, make)
        assert big < 1.0 or big <= 8 * small, (shape, make("")[:5], small, big)


def test_numeric_date_written_the_same_way_in_answer_and_passage_is_kept():
    # found by the live run: both the answer and the passage have the two readings of 12.03.2022
    a = "Judgment was delivered on 12.03.2022 [1]."
    assert check_answer(a, ["Judgment was delivered on 12.03.2022 by three judges."]) == a
    a = "Judgment was delivered on 12/03/2022 [1][2]."
    assert check_answer(a, ["Delivered 12 March 2022.", "Also 12 March 2022."]) == a
