"""Unit tests for Reciprocal Rank Fusion and the fuse/re-rank steps."""
import uuid

import pytest

from app.services import hybrid_search as hs
from app.services.fusion import rrf


@pytest.mark.unit
def test_rrf_scores_are_reciprocal_ranks():
    fused = dict(rrf([["a", "b"], ["b", "c"]], k=60))
    assert fused["a"] == pytest.approx(1 / 61)
    assert fused["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert fused["c"] == pytest.approx(1 / 62)


@pytest.mark.unit
def test_rrf_item_in_both_lists_beats_single_list_items():
    order = [item for item, _ in rrf([["a", "b", "x"], ["c", "d", "x"]], k=60)]
    # x is 3rd in both lists: 2/63 > 1/61, so it wins.
    assert order[0] == "x"


@pytest.mark.unit
def test_rrf_keeps_items_found_by_one_list_only():
    order = [item for item, _ in rrf([["v1"], ["k1", "k2"]], k=60)]
    assert set(order) == {"v1", "k1", "k2"}


@pytest.mark.unit
def test_rrf_ties_are_deterministic():
    assert rrf([["a"], ["b"]], k=60) == rrf([["a"], ["b"]], k=60)
    assert [i for i, _ in rrf([["a"], ["b"]], k=60)] == ["a", "b"]


def _chunk(vec=None, bm=None, text="t"):
    return hs.RetrievedChunk(chunk_id=uuid.uuid4(), document_id=uuid.uuid4(),
                             document_title="d", content=text, score=0.0, case_id=None,
                             chunk_index=0, vector_rank=vec, bm25_rank=bm)


@pytest.mark.unit
def test_fuse_scores_are_between_zero_and_one():
    top = _chunk(vec=1, bm=1)
    kw_only = _chunk(bm=2)
    out = hs.fuse([kw_only, top])
    assert out[0] is top and out[0].score == pytest.approx(1.0)
    assert 0 < out[1].score < 1


@pytest.mark.unit
def test_fuse_single_branch_uses_that_branch_only():
    a, b = _chunk(vec=2, bm=1), _chunk(vec=1)
    assert [c.chunk_id for c in hs.fuse([a, b], ("vector",))] == [b.chunk_id, a.chunk_id]


@pytest.mark.unit
def test_rerank_reorders_and_sets_scores(monkeypatch):
    a, b = _chunk(text="a"), _chunk(text="b")
    monkeypatch.setattr(hs, "rerank", lambda q, passages: [-2.0, 3.0])
    out = hs.apply_rerank("q", [a, b])
    assert out == [b, a]
    assert b.rerank_score == 3.0 and 0.5 < b.score < 1 and a.score < 0.5


@pytest.mark.unit
def test_rerank_failure_keeps_fused_order(monkeypatch):
    a, b = _chunk(), _chunk()
    monkeypatch.setattr(hs, "rerank", lambda q, passages: None)
    assert hs.apply_rerank("q", [a, b]) == [a, b]


@pytest.mark.unit
def test_reranker_returns_none_when_model_fails(monkeypatch):
    from app.services import reranker

    def boom():
        raise RuntimeError("no model")

    monkeypatch.setattr(reranker, "_model", boom)
    assert reranker.rerank("q", ["p"]) is None
    assert reranker.rerank("q", []) == []
