"""Shared helpers for the retrieval evaluation: DB access, dataset loading,
and mapping evidence quotes to the chunk(s) that contain them."""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")

EVAL_DIR = Path(__file__).parent
DATASET = EVAL_DIR / "dataset"
RESULTS = EVAL_DIR / "results"

# Fixed id so every run queries the same eval user's documents.
EVAL_USER_ID = uuid.UUID("00000000-0000-4000-8000-00000000e7a1")
EVAL_USER_EMAIL = "eval@casecompass.local"

# A chunk "covers" an evidence quote when it holds at least this share of it.
COVER_FRACTION = 0.5

# About a third of questions are "dev" (tuning allowed); the rest are a held-out
# "test" split that tuning must never look at.
DEV_SHARE = 1 / 3


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def split_of(qid: str) -> str:
    h = int(hashlib.sha256(qid.encode()).hexdigest(), 16) % 1000
    return "dev" if h < DEV_SHARE * 1000 else "test"


@dataclass
class Question:
    qid: str
    doc_id: str
    question: str
    reference_answer: str
    evidence: list[str]
    type: str
    split: str = ""
    # Filled by attach_references():
    acceptable: list[set[str]] = field(default_factory=list)  # per quote: chunk ids covering it
    relevant: set[str] = field(default_factory=set)  # union of the above


def load_corpus() -> list[dict]:
    return json.loads((DATASET / "corpus.json").read_text())


_QID_RE = re.compile(r'"qid"\s*:\s*"([^"]+)"')


def load_questions(split: str | None = None, docs: list[str] | None = None) -> list[Question]:
    """All questions, optionally only one split ("dev"/"test") or some documents.

    The split is a hash of the question id (`split_of`), so it is decided from the
    raw line before anything is parsed: a line of another split is skipped without
    being JSON-decoded or turned into a `Question`. Loading "dev" therefore never
    parses a test-split question (T-A6-4). The ids of those lines are still read
    from the file text, which is unavoidable, but no question or answer text of the
    test split is decoded.
    """
    out = []
    for f in sorted((DATASET / "questions").glob("*.jsonl")):
        if docs is not None and f.stem not in docs:
            continue
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            m = _QID_RE.search(line)
            qid = m.group(1) if m else json.loads(line)["qid"]
            if split not in (None, "all") and split_of(qid) != split:
                continue
            d = json.loads(line)
            q = Question(**{k: d[k] for k in (
                "qid", "doc_id", "question", "reference_answer", "evidence", "type")})
            q.split = split_of(q.qid)
            out.append(q)
    return out


def chunk_spans(doc_text: str, chunks: list[str]) -> list[tuple[int, int]]:
    """Locate each chunk in the whitespace-normalised document, in order."""
    doc = norm(doc_text)
    spans, cursor = [], 0
    for c in chunks:
        c = norm(c)
        start = doc.find(c, max(0, cursor - len(c)))
        if start < 0:
            start = doc.find(c)
        if start < 0:
            raise ValueError(f"chunk not found in document: {c[:60]!r}")
        spans.append((start, start + len(c)))
        cursor = start + 1
    return spans


def attach_references(questions: list[Question], chunk_index: dict[str, list[tuple[str, int, int]]],
                      doc_texts: dict[str, str]) -> None:
    """chunk_index: doc_id -> [(chunk_id, start, end)] in normalised coordinates."""
    for q in questions:
        q.acceptable, q.relevant = [], set()
        doc = norm(doc_texts[q.doc_id])
        for ev in q.evidence:
            ev = norm(ev)
            s = doc.find(ev)
            if s < 0:
                raise ValueError(f"{q.qid}: evidence not in document")
            e = s + len(ev)
            covering = {
                cid for cid, cs, ce in chunk_index[q.doc_id]
                if max(0, min(e, ce) - max(s, cs)) >= COVER_FRACTION * len(ev)
            }
            if not covering:  # quote straddles two chunks: take the best-overlapping one
                best = max(chunk_index[q.doc_id], key=lambda t: min(e, t[2]) - max(s, t[1]))
                covering = {best[0]}
            q.acceptable.append(covering)
            q.relevant |= covering


def database_url() -> str:
    return os.environ.get(
        "EVAL_DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/case_compass_eval",
    )
