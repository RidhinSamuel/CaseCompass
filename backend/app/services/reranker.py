"""Cross-encoder re-ranking.

A cross-encoder reads the query and one chunk together and outputs a
relevance score. It is more accurate than comparing two separately computed
embeddings, but costs one model run per chunk, so it is applied only to the
top RERANK_CANDIDATES chunks after fusion.

The model (default Xenova/ms-marco-MiniLM-L-6-v2, ~22M parameters, ONNX via
onnxruntime, app/services/onnx_models.py) is loaded lazily once per process. If it cannot be loaded or fails,
`rerank` returns None and the caller keeps the fused order.
"""
from __future__ import annotations

import logging
import time
from functools import lru_cache

from app.core.config import settings
from app.core.observability import metrics

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _model():
    from app.services.onnx_models import OnnxCrossEncoder

    providers = (
        ["CUDAExecutionProvider", "CPUExecutionProvider"]
        if settings.embedding_device == "cuda"
        else None
    )
    return OnnxCrossEncoder(
        model_name=settings.rerank_model,
        cache_dir=settings.embedding_cache_dir,
        providers=providers,
    )


def rerank(query: str, passages: list[str]) -> list[float] | None:
    """Relevance score per passage (higher is better), or None on failure."""
    if not passages:
        return []
    start = time.perf_counter()
    try:
        scores = [
            float(s)
            for s in _model().rerank(query, passages, batch_size=settings.rerank_batch_size)
        ]
    except Exception:  # noqa: BLE001 - re-ranking is an optional quality step
        log.warning("Re-ranker failed; keeping fused order", exc_info=True)
        metrics.observe_rerank(time.perf_counter() - start, ok=False)
        return None
    metrics.observe_rerank(time.perf_counter() - start, ok=True)
    return scores
