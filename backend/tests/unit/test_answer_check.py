"""Deterministic post-check on the model's answer (T-D1-4).

Every number in the answer must appear in at least one passage the answer cites with [n];
an answer with no valid citation is replaced by the standard "could not find" sentence.
"""
import pytest

from app.services.rag import CONFLICT_ANSWER, NOT_FOUND_ANSWER, check_answer

P = [
    "The Court held that the builder must pay interest at 9% per annum from 26 September 2020.",
    "The charge of Rs 3,50,000 for the car-parking space is set aside.",
    "REGISTRY CORRECTION NOTICE: the binding rate is 18% per annum.",
]


def test_answer_with_supported_number_and_citation_is_kept():
    a = "The builder must pay interest at 9% per annum [1]."
    assert check_answer(a, P) == a


def test_commas_in_numbers_are_ignored():
    a = "The charge of Rs 350000 was set aside [2]."
    assert check_answer(a, P) == a


def test_number_missing_from_cited_passages_is_replaced():
    assert check_answer("The rate is 12% per annum [1].", P) == CONFLICT_ANSWER


def test_number_only_in_uncited_passage_is_replaced():
    assert check_answer("The rate is 18% per annum [1].", P) == CONFLICT_ANSWER


def test_number_in_any_cited_passage_is_enough():
    a = "Interest is 9% [1], although a notice claims 18% [3]."
    assert check_answer(a, P) == a


def test_grouped_citation_markers():
    a = "Interest is 9% [1, 3]."
    assert check_answer(a, P) == a


def test_no_citation_is_replaced_by_not_found():
    assert check_answer("The rate is 9% per annum.", P) == NOT_FOUND_ANSWER


def test_citation_to_nonexistent_passage_counts_as_none():
    assert check_answer("The rate is 9% [7].", P) == NOT_FOUND_ANSWER


def test_not_found_sentence_passes_through():
    assert check_answer(NOT_FOUND_ANSWER, P) == NOT_FOUND_ANSWER


def test_citation_numbers_are_not_checked_as_facts():
    a = "Yes [2]."
    assert check_answer(a, P) == a


def test_number_inside_longer_number_does_not_match():
    # "9" must not be satisfied by "2020" or "350000"
    assert check_answer("The rate is 9 [2].", P) == CONFLICT_ANSWER


@pytest.mark.parametrize("a", ["", "   "])
def test_empty_answer_is_not_found(a):
    assert check_answer(a, P) == NOT_FOUND_ANSWER


def test_answer_question_applies_the_check(monkeypatch):
    import uuid

    from app.services import rag
    from app.services.hybrid_search import RetrievedChunk

    chunks = [RetrievedChunk(uuid.uuid4(), uuid.uuid4(), "d", P[0], 1.0, None, 0)]
    monkeypatch.setattr(rag, "embed_query", lambda q: [0.0])
    monkeypatch.setattr(rag, "hybrid_search", lambda *a, **k: chunks)
    monkeypatch.setattr(rag, "_generate", lambda messages: "The rate is 18% [1].")
    assert rag.answer_question(None, user_id=uuid.uuid4(), query="rate?").answer == CONFLICT_ANSWER
    monkeypatch.setattr(rag, "_generate", lambda messages: "The rate is 9% [1].")
    assert rag.answer_question(None, user_id=uuid.uuid4(), query="rate?").answer.endswith("[1].")
