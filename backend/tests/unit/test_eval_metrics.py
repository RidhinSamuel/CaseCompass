"""Unit tests for the evaluation harness maths (CC-111): relevance mapping and the
retrieval metrics, checked against values worked out by hand."""
import math

import pytest

from eval.common import COVER_FRACTION, Question, attach_references, chunk_spans, norm
from eval.metrics import (
    bootstrap_ci,
    precision_ids,
    recall_ids,
    score,
    score_ragas,
    summarize,
)

pytestmark = pytest.mark.unit


def _q(acceptable, relevant=None):
    q = Question("q1", "d", "?", "a", ["x"], "exact")
    q.acceptable = [set(a) for a in acceptable]
    q.relevant = set(relevant) if relevant is not None else set().union(*q.acceptable)
    return q


# ----------------------------------------------------------- metric arithmetic

def test_one_of_two_quotes_found_at_rank_two():
    q = _q([{"c1"}, {"c2"}])
    m = score(q, ["c3", "c1", "c4", "c5", "c6"], 5)
    assert m["context_precision"] == pytest.approx(1 / 5)
    assert m["context_recall"] == pytest.approx(1 / 2)
    assert m["hit@5"] == 1.0
    assert m["mrr@10"] == pytest.approx(1 / 2)
    # DCG = 1/log2(3); ideal = 1 + 1/log2(3)
    dcg = 1 / math.log2(3)
    assert m["ndcg@10"] == pytest.approx(dcg / (1 + dcg))


def test_perfect_ranking():
    q = _q([{"c1"}, {"c2"}])
    m = score(q, ["c1", "c2", "x", "y", "z"], 5)
    assert m["context_precision"] == pytest.approx(2 / 5)
    assert m["context_recall"] == 1.0
    assert m["hit@5"] == 1.0 and m["mrr@10"] == 1.0
    assert m["ndcg@10"] == pytest.approx(1.0)


def test_nothing_relevant_retrieved_scores_zero():
    q = _q([{"c1"}])
    m = score(q, ["a", "b", "c", "d", "e"], 5)
    assert m == {"context_precision": 0.0, "context_recall": 0.0, "hit@5": 0.0,
                 "mrr@10": 0.0, "ndcg@10": 0.0}


def test_empty_retrieval_scores_zero_not_nan():
    m = score(_q([{"c1"}]), [], 5)
    assert m["context_precision"] == 0.0 and m["context_recall"] == 0.0


def test_hit_depends_on_k_but_mrr_looks_to_rank_ten():
    q = _q([{"c1"}])
    ids = ["a", "b", "c", "d", "e", "c1", "g", "h", "i", "j"]
    m = score(q, ids, 5)
    assert m["hit@5"] == 0.0 and m["context_recall"] == 0.0
    assert m["mrr@10"] == pytest.approx(1 / 6)
    assert score(q, ids, 6)["hit@6"] == 1.0
    assert score(q, ids, 3)["hit@3"] == 0.0


def test_rank_eleven_is_outside_mrr_and_ndcg_window():
    q = _q([{"c1"}])
    ids = [f"x{i}" for i in range(10)] + ["c1"]
    m = score(q, ids, 5)
    assert m["mrr@10"] == 0.0 and m["ndcg@10"] == 0.0


def test_overlapping_chunks_are_alternatives_for_one_quote():
    # One quote lies in the overlap of c1 and c2: either chunk finds it, and both are
    # relevant for precision, but recall counts the quote once.
    q = _q([{"c1", "c2"}])
    one = score(q, ["c1", "x", "y", "z", "w"], 5)
    both = score(q, ["c1", "c2", "x", "y", "z"], 5)
    assert one["context_recall"] == 1.0 and both["context_recall"] == 1.0
    assert one["context_precision"] == pytest.approx(1 / 5)
    assert both["context_precision"] == pytest.approx(2 / 5)


def test_duplicate_ids_count_once_in_precision():
    assert precision_ids(["a", "a", "b"], ["a"]) == pytest.approx(1 / 2)
    assert recall_ids(["a", "a"], ["a", "b"]) == pytest.approx(1 / 2)


def test_undefined_cases_are_nan():
    assert math.isnan(precision_ids([], ["a"]))
    assert math.isnan(recall_ids(["a"], []))


def test_precision_ceiling_with_one_relevant_chunk():
    # With one relevant chunk the best possible precision@5 is 0.2.
    q = _q([{"c1"}])
    assert score(q, ["c1", "a", "b", "c", "d"], 5)["context_precision"] == pytest.approx(0.2)


def test_matches_ragas_when_installed():
    pytest.importorskip("ragas")
    q = _q([{"c1"}, {"c2", "c3"}, {"c4"}])
    for ids in (["c1", "c3", "x", "y", "z"], ["x"] * 5, ["c1", "c2", "c3", "c4", "x"], []):
        m = score(q, ids, 5)
        p, r = score_ragas(q, ids, 5)
        assert m["context_precision"] == pytest.approx(p)
        assert m["context_recall"] == pytest.approx(r)


# ------------------------------------------------------------ bootstrap intervals

def test_bootstrap_ci_is_reproducible_and_brackets_the_mean():
    vals = [0.0, 1.0, 1.0, 0.5, 0.0, 1.0, 0.5, 1.0]
    lo, hi = bootstrap_ci(vals, seed=0)
    assert (lo, hi) == bootstrap_ci(vals, seed=0)
    assert lo <= sum(vals) / len(vals) <= hi
    assert lo >= 0.0 and hi <= 1.0


def test_bootstrap_ci_of_a_constant_has_no_width():
    assert bootstrap_ci([0.25] * 10) == (0.25, 0.25)


def test_bootstrap_ci_rejects_empty():
    with pytest.raises(ValueError):
        bootstrap_ci([])


def test_summarize_reports_mean_and_interval_per_metric():
    rows = [{"context_recall": 1.0, "hit@5": 1.0}, {"context_recall": 0.0, "hit@5": 1.0}]
    s = summarize(rows, ("context_recall", "hit@5", "missing"))
    assert s["context_recall"]["mean"] == 0.5
    assert s["hit@5"]["ci95"] == [1.0, 1.0]
    assert "missing" not in s


# ------------------------------------------------------ relevance mapping (50% rule)

DOC = "alpha " * 10 + "BETA GAMMA DELTA EPSILON ZETA " + "omega " * 10  # one long line


def _index(doc, cuts):
    """chunk_index for chunks that split `doc` (normalised) at the given offsets."""
    d = norm(doc)
    bounds = [0, *cuts, len(d)]
    return {"d": [(f"c{i}", bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]}, d


def _question(evidence):
    return Question("q", "d", "?", "a", evidence, "exact")


def test_chunk_covering_at_least_half_the_quote_is_relevant():
    d = norm(DOC)
    ev = "BETA GAMMA DELTA EPSILON ZETA"  # 29 characters
    start = d.index(ev)
    # c0 holds 12 characters of the quote (41%), c1 holds 17 (59%)
    idx = {"d": [("c0", 0, start + 12), ("c1", start + 12, len(d))]}
    q = _question([ev])
    attach_references([q], idx, {"d": DOC})
    assert q.acceptable == [{"c1"}] and q.relevant == {"c1"}


def test_exactly_half_counts_for_both_chunks():
    d = norm(DOC)
    ev = "BETA GAMMA DELTA EPSILON ZET"  # 28 characters
    start = d.index(ev)
    idx = {"d": [("c0", 0, start + 14), ("c1", start + 14, len(d))]}
    q = _question([ev])
    attach_references([q], idx, {"d": DOC})
    assert COVER_FRACTION == 0.5
    assert q.acceptable == [{"c0", "c1"}]


def test_straddling_quote_falls_back_to_the_larger_share():
    d = norm("w" * 10 + " " + "x" * 10 + " " + "y" * 10 + " " + "z" * 10)  # 43 characters
    ev = d[5:35]  # 30 characters: 6 in a, 11 in b, 11 in c, 2 in d: none reaches 15
    idx = {"d": [("a", 0, 11), ("b", 11, 22), ("c", 22, 33), ("d", 33, 43)]}
    q = _question([ev])
    attach_references([q], idx, {"d": d})
    assert q.acceptable == [{"b"}]  # b and c tie on 11; max() keeps the first


def test_quote_in_two_overlapping_chunks_gives_both():
    d = norm("x" * 30 + " QUOTE-TEXT-HERE " + "y" * 30)
    s = d.index("QUOTE")
    idx = {"d": [("a", 0, s + 12), ("b", s - 2, len(d))]}
    q = _question(["QUOTE-TEXT-HERE"])
    attach_references([q], idx, {"d": d})
    assert q.acceptable == [{"a", "b"}] and q.relevant == {"a", "b"}


def test_evidence_missing_from_the_document_is_an_error():
    q = _question(["this text is not in the document"])
    with pytest.raises(ValueError, match="evidence not in document"):
        attach_references([q], {"d": [("a", 0, 5)]}, {"d": DOC})


def test_whitespace_differences_do_not_break_matching():
    doc = "The  court\nheld that\tthe contract was void for want of consideration."
    d = norm(doc)
    idx = {"d": [("a", 0, len(d))]}
    q = _question(["held that the contract was void"])
    attach_references([q], idx, {"d": doc})
    assert q.relevant == {"a"}


def test_chunk_spans_follow_the_document_order():
    doc = "aaa bbb ccc ddd eee"
    spans = chunk_spans(doc, ["aaa bbb", "bbb ccc", "ddd eee"])
    assert spans == [(0, 7), (4, 11), (12, 19)]


def test_chunk_spans_rejects_a_chunk_not_in_the_document():
    with pytest.raises(ValueError, match="chunk not found"):
        chunk_spans("aaa bbb", ["zzz"])
