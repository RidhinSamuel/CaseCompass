"""Smoke: the evaluation harness runs end to end on a 3-document subset (CC-111).

No database and no models: the app's real chunker cuts the documents, the harness
maps evidence quotes to chunks and scores a retriever, and the retriever is a tiny
word-overlap stand-in. This catches a broken harness (dataset loading, chunk
mapping, scoring, summary) on every push without downloading anything.
"""
import re

import pytest

from app.services.chunker import chunk_text
from eval.common import (
    DATASET,
    attach_references,
    chunk_spans,
    load_questions,
    norm,
)
from eval.metrics import score, summarize

pytestmark = pytest.mark.smoke

DOCS = ["meera_raghavan", "cap_03", "cap_04"]


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 3}


@pytest.fixture(scope="module")
def world():
    texts = {d: (DATASET / "corpus" / f"{d}.txt").read_text() for d in DOCS}
    chunks, index = {}, {}
    for d, text in texts.items():
        cs = chunk_text(text)
        spans = chunk_spans(text, cs)
        index[d] = [(f"{d}#{i}", s, e) for i, (s, e) in enumerate(spans)]
        for i, c in enumerate(cs):
            chunks[f"{d}#{i}"] = c
    questions = [q for q in load_questions(docs=DOCS)]
    attach_references([q for q in questions if q.evidence], index, texts)
    return chunks, questions


def _search(chunks, query, k):
    qw = _words(query)
    ranked = sorted(chunks, key=lambda cid: (-len(qw & _words(chunks[cid])), cid))
    return ranked[:k]


def test_the_subset_has_questions_and_chunks(world):
    chunks, questions = world
    assert len(chunks) > 20
    assert len(questions) >= 30
    assert {q.doc_id for q in questions} == set(DOCS)
    assert any(q.split == "dev" for q in questions) and any(q.split == "test" for q in questions)


def test_every_evidence_quote_maps_to_a_chunk(world):
    _, questions = world
    for q in questions:
        if q.evidence:
            assert len(q.acceptable) == len(q.evidence) and all(q.acceptable)
            assert q.relevant


def test_an_oracle_retriever_scores_perfect_recall(world):
    chunks, questions = world
    answerable = [q for q in questions if q.evidence]
    for q in answerable:
        ids = sorted(q.relevant)[:5]
        m = score(q, ids, 5)
        assert m["context_recall"] == 1.0 and m["hit@5"] == 1.0, q.qid


def test_a_word_overlap_retriever_runs_through_scoring_and_summary(world):
    chunks, questions = world
    rows = []
    for q in questions:
        if not q.evidence:
            continue
        ids = _search(chunks, q.question, 10)
        rows.append({"qid": q.qid, **score(q, ids, 5)})
    assert len(rows) > 25
    s = summarize(rows)
    for key, v in s.items():
        assert 0.0 <= v["mean"] <= 1.0 and v["ci95"][0] <= v["mean"] <= v["ci95"][1], key
    # a word-overlap search over three documents must beat chance clearly
    assert s["hit@5"]["mean"] > 0.5


def test_chunks_really_come_from_their_documents(world):
    chunks, _ = world
    texts = {d: norm((DATASET / "corpus" / f"{d}.txt").read_text()) for d in DOCS}
    for cid, c in list(chunks.items())[:40]:
        assert norm(c) in texts[cid.split("#")[0]]
