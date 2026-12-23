"""Unit tests for the evaluation dataset (CC-111): split integrity (frozen, disjoint,
50/100), question schema, no question text inside the corpus, and the tuning ledger's
dev-only, append-only bookkeeping. They read only files; no database, no models."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

from eval.common import DATASET, load_corpus, load_questions, norm, split_of

pytestmark = pytest.mark.unit

sys.path.insert(0, str(DATASET))  # check_questions.py lives next to the data
import check_questions  # noqa: E402

MANIFEST = json.loads((DATASET / "split_manifest.json").read_text())
QUESTIONS = load_questions()
DEV = [q for q in QUESTIONS if q.split == "dev"]
TEST = [q for q in QUESTIONS if q.split == "test"]


# ----------------------------------------------------------------------- split

def test_split_sizes_are_50_dev_and_100_test():
    assert len(QUESTIONS) == 150
    assert (len(DEV), len(TEST)) == (50, 100)
    assert (MANIFEST["n_dev"], MANIFEST["n_test"]) == (50, 100)


def test_dev_and_test_are_disjoint_and_cover_everything():
    dev, test = {q.qid for q in DEV}, {q.qid for q in TEST}
    assert not dev & test
    assert dev | test == {q.qid for q in QUESTIONS}


def test_split_is_frozen_to_the_committed_manifest():
    assert sorted(q.qid for q in DEV) == MANIFEST["dev"]
    test_ids = "\n".join(sorted(q.qid for q in TEST))
    assert hashlib.sha256(test_ids.encode()).hexdigest() == MANIFEST["test_sha256"]


def test_split_of_is_a_pure_function_of_the_question_id():
    assert split_of("cap_03-q01") == split_of("cap_03-q01")
    # hash(sha256) % 1000 < 333 is dev; known examples pin the rule
    for qid in MANIFEST["dev"][:5]:
        assert split_of(qid) == "dev"
    assert load_questions("dev") == DEV or [q.qid for q in load_questions("dev")] == [
        q.qid for q in DEV]
    assert all(q.split == "test" for q in load_questions("test"))


def test_load_questions_can_filter_by_document():
    only = load_questions(docs=["cap_03"])
    assert only and {q.doc_id for q in only} == {"cap_03"}


def test_no_question_text_is_shared_between_dev_and_test():
    dev = {norm(q.question).lower() for q in DEV}
    assert not dev & {norm(q.question).lower() for q in TEST}


def test_one_known_evidence_quote_is_shared_between_dev_and_test():
    """A dev and a test question can point at the same passage. Today that is exactly one
    pair (the dev side is cap_08-q10); a new overlap should be a deliberate decision."""
    ev_test = {norm(e) for q in TEST for e in q.evidence}
    shared = [q.qid for q in DEV if any(norm(e) in ev_test for e in q.evidence)]
    assert shared == ["cap_08-q10"]


# ---------------------------------------------------------------------- schema

def test_every_question_file_passes_the_dataset_checker():
    files = sorted((DATASET / "questions").glob("*.jsonl"))
    assert len(files) == 13
    assert sum(check_questions.check(f) for f in files) == 0


def test_qids_are_unique_and_prefixed_by_their_document():
    ids = [q.qid for q in QUESTIONS]
    assert len(ids) == len(set(ids))
    assert all(q.qid.startswith(q.doc_id + "-q") for q in QUESTIONS)


def test_question_counts_by_type():
    assert Counter(q.type for q in QUESTIONS) == {
        "exact": 50, "paraphrase": 50, "multi_chunk": 37, "unanswerable": 13}


def test_answerable_have_evidence_and_unanswerable_have_none():
    for q in QUESTIONS:
        assert bool(q.evidence) == (q.type != "unanswerable"), q.qid
        assert q.question.strip().endswith("?") or len(q.question) > 10
        assert q.reference_answer.strip()


def test_dev_has_46_answerable_questions():
    assert sum(1 for q in DEV if q.evidence) == 46


# ----------------------------------------------------------------------- corpus

def test_corpus_files_match_corpus_json_and_the_question_files():
    ids = {d["doc_id"] for d in load_corpus()}
    assert len(ids) == 13
    assert ids == {p.stem for p in (DATASET / "corpus").glob("*.txt")}
    assert ids == {p.stem for p in (DATASET / "questions").glob("*.jsonl")}
    assert {q.doc_id for q in QUESTIONS} == ids


def test_corpus_selection_metadata_contains_no_question_text():
    meta = json.dumps(load_corpus()).lower()
    for q in QUESTIONS:
        assert norm(q.question).lower() not in meta


def test_no_question_text_is_inside_a_corpus_document():
    docs = [norm((DATASET / "corpus" / f"{d['doc_id']}.txt").read_text()).lower()
            for d in load_corpus()]
    for q in QUESTIONS:
        # (reference answers are excluded on purpose: they quote the document)
        needle = norm(q.question).lower()
        assert not any(needle in d for d in docs), f"{q.qid} text is in the corpus"


# ---------------------------------------------------------------------- ledger

LEDGER = Path(__file__).resolve().parents[2] / "eval" / "results" / "tuning_ledger.json"


def _ledger():
    return json.loads(LEDGER.read_text())


def test_tuning_ledger_is_dev_only_and_append_only_in_shape():
    ledger = _ledger()
    assert [r["id"] for r in ledger] == list(range(1, len(ledger) + 1))
    assert len({r["name"] for r in ledger}) == len(ledger)
    assert ledger[0]["name"] == "baseline"
    assert len(ledger) <= 40  # CC-114: at most 40 trials
    dev = {q.qid for q in DEV if q.evidence}
    for r in ledger:
        assert r["split"] == "dev"
        assert set(r["per_question"]) == dev, r["name"]
        assert r["bootstrap_seed"] == 0 and r["date"]


def test_tuning_ledger_numbers_match_their_per_question_scores():
    for r in _ledger():
        pq = r["per_question"].values()
        assert r["metrics"]["recall"] == pytest.approx(sum(x["recall"] for x in pq) / len(pq))
        assert r["metrics"]["hit5"] == pytest.approx(sum(x["hit5"] for x in pq) / len(pq))


def test_the_tuner_loads_only_the_dev_split():
    src = (Path(__file__).resolve().parents[2] / "eval" / "tune.py").read_text()
    assert 'load_questions("dev")' in src
    assert "summary_test" not in src and "v4.json" not in src
    assert '"test"' not in src.replace('"""', "")


def test_loading_dev_never_constructs_or_decodes_a_test_question(monkeypatch):
    """T-A6-4: test-split lines are skipped on the raw text, before json decoding and
    before a Question is built."""
    import json as _json

    import eval.common as common

    test_ids = {q.qid for q in load_questions("test")}
    assert test_ids, "the dataset must have test questions for this test to mean anything"

    built, decoded = [], []
    real_question, real_loads = common.Question, common.json.loads

    def spy_question(**kw):
        built.append(kw["qid"])
        return real_question(**kw)

    def spy_loads(text, *a, **k):
        d = real_loads(text, *a, **k)
        decoded.append(d["qid"] if isinstance(d, dict) and "qid" in d else None)
        return d

    monkeypatch.setattr(common, "Question", spy_question)
    monkeypatch.setattr(common.json, "loads", spy_loads)
    dev = common.load_questions("dev")
    assert dev and not (set(built) & test_ids)
    assert not (set(decoded) & test_ids)
    assert {q.qid for q in dev} == set(built)
    assert _json  # keep the import used
