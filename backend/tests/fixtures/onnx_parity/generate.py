"""Build (or check) the stored parity data for the local ONNX embedder and re-ranker (T-D15).

The vectors and scores in `baseline.npz` were produced by the fastembed implementation that
shipped before D15, through the app's own `embed_texts`, `embed_query` and `rerank`. The parity
test (tests/unit/test_d15_onnx_parity.py) recomputes them with the current code and compares.

    cd backend && EMBEDDING_CACHE_DIR=/path/to/models JWT_SECRET_KEY=x \
        uv run python tests/fixtures/onnx_parity/generate.py [--out baseline.npz]

Only re-generate it on purpose (new model, new chunker): it is the reference the code is held to.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np

from app.services.chunker import chunk_text
from app.services.embeddings import embed_query, embed_texts
from app.services.reranker import rerank
from eval.common import DATASET, load_corpus, load_questions

HERE = Path(__file__).parent
N_RERANK_QUESTIONS = 10
PASSAGES_PER_QUESTION = 5  # 10 x 5 = 50 query/passage pairs


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def corpus_chunks() -> list[str]:
    chunks: list[str] = []
    for meta in load_corpus():
        chunks += chunk_text((DATASET / "corpus" / f"{meta['doc_id']}.txt").read_text())
    return chunks


def dev_questions() -> list[str]:
    return [q.question for q in load_questions("dev")]


def rerank_pairs(questions: list[str], n_chunks: int) -> list[tuple[str, list[int]]]:
    """Deterministic (question, passage indices) groups: spread over the whole corpus."""
    return [
        (q, [(i * 41 + j * 53) % n_chunks for j in range(PASSAGES_PER_QUESTION)])
        for i, q in enumerate(questions[:N_RERANK_QUESTIONS])
    ]


def compute() -> dict[str, np.ndarray]:
    chunks, questions = corpus_chunks(), dev_questions()
    groups = rerank_pairs(questions, len(chunks))
    scores = [rerank(q, [chunks[i] for i in idx]) for q, idx in groups]
    assert all(s is not None for s in scores), "re-ranker unavailable"
    return {
        "chunk_sha": np.array([sha(c) for c in chunks]),
        "chunk_vecs": np.array(embed_texts(chunks), dtype=np.float32),
        "question_sha": np.array([sha(q) for q in questions]),
        "question_vecs": np.array([embed_query(q) for q in questions], dtype=np.float32),
        "rerank_idx": np.array([idx for _, idx in groups], dtype=np.int32),
        "rerank_scores": np.array(scores, dtype=np.float64),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "baseline.npz"))
    out = Path(ap.parse_args().out)
    data = compute()
    np.savez_compressed(out, **data)
    print(f"wrote {out} ({out.stat().st_size} bytes):",
          {k: v.shape for k, v in data.items()})
