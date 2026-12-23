"""Local ONNX text models: a sentence embedder and a cross-encoder, on onnxruntime + tokenizers.

This replaces the `fastembed` package (T-D15). fastembed needs Pillow for its image models, and
Pillow carries an advisory with no fixed release; the app embeds text only, so the dependency
was removed instead of waived. The steps below reproduce what fastembed did for the two models
the app uses, and the parity test (tests/functional/test_d15_onnx_parity.py) holds them to the
vectors and scores fastembed produced:

- download the ONNX file and tokenizer files from the Hugging Face Hub into `cache_dir`;
- tokenizer: truncate to the stricter of `model_max_length` / `max_length` from
  tokenizer_config.json, pad to the longest item of each batch;
- embedder: mean pooling over the attention mask (float64 sum), L2 normalisation, back to the
  model dtype; cross-encoder: first logit of the model output.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

# Files fetched next to the ONNX file (the same list fastembed used).
_TOKENIZER_FILES = ["config.json", "tokenizer.json", "tokenizer_config.json",
                    "special_tokens_map.json"]


@dataclass(frozen=True)
class ModelSource:
    """Where a model lives on the Hugging Face Hub."""

    repo: str
    onnx_file: str = "onnx/model.onnx"


# Names the settings accept -> Hub repository. Any other name is treated as a Hub repository that
# holds `onnx/model.onnx` and the tokenizer files.
KNOWN_MODELS: dict[str, ModelSource] = {
    "sentence-transformers/all-MiniLM-L6-v2": ModelSource(
        repo="Qdrant/all-MiniLM-L6-v2-onnx", onnx_file="model.onnx"
    ),
    "Xenova/ms-marco-MiniLM-L-6-v2": ModelSource(repo="Xenova/ms-marco-MiniLM-L-6-v2"),
}


def resolve_source(model_name: str) -> ModelSource:
    return KNOWN_MODELS.get(model_name) or ModelSource(repo=model_name)


def download_model(model_name: str, cache_dir: str | None = None) -> tuple[Path, Path]:
    """Fetch (or find in the cache) the model; returns (onnx file, directory with tokenizer)."""
    from huggingface_hub import snapshot_download

    src = resolve_source(model_name)
    wanted = dict(repo_id=src.repo, allow_patterns=[*_TOKENIZER_FILES, src.onnx_file],
                  cache_dir=cache_dir)
    try:  # the baked-in / cached copy first: no network round trip once the model is on disk
        folder = Path(snapshot_download(**wanted, local_files_only=True))
        if not (folder / src.onnx_file).exists():
            raise FileNotFoundError(src.onnx_file)
    except Exception:  # noqa: BLE001 - not cached (or incomplete): download it
        folder = Path(snapshot_download(**wanted))
    onnx_path = folder / src.onnx_file
    if not onnx_path.exists():
        raise FileNotFoundError(f"{src.onnx_file} not found in Hugging Face repo {src.repo}")
    return onnx_path, folder


def _valid_limit(value: Any) -> int | None:
    # transformers writes 1e30 when the limit is unknown; zero/null/bool are not limits either
    if isinstance(value, bool) or not isinstance(value, int) or not 0 < value <= sys.maxsize:
        return None
    return value


def load_tokenizer(model_dir: Path):
    """Tokenizer with truncation and batch-longest padding set up like fastembed did."""
    from tokenizers import AddedToken, Tokenizer

    config_path = model_dir / "config.json"
    config = json.loads(config_path.read_text()) if config_path.exists() else {}
    tok_cfg = json.loads((model_dir / "tokenizer_config.json").read_text())
    limits = [
        v
        for v in (_valid_limit(tok_cfg.get("model_max_length")), _valid_limit(tok_cfg.get("max_length")))
        if v is not None
    ]
    if not limits:
        raise ValueError(f"No usable max length in tokenizer_config.json of {model_dir}")

    tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    truncation = tokenizer.truncation or {}
    tokenizer.enable_truncation(
        max_length=min(limits),
        direction=tok_cfg.get("truncation_side") or truncation.get("direction", "right"),
    )

    special_path = model_dir / "special_tokens_map.json"
    special = json.loads(special_path.read_text()) if special_path.exists() else {}
    for value in special.values():
        for token in value if isinstance(value, list) else [value]:
            if isinstance(token, str):
                tokenizer.add_special_tokens([token])
            elif isinstance(token, dict):
                tokenizer.add_special_tokens([AddedToken(**token)])

    padding = tokenizer.padding or {}
    pad_token = padding.get("pad_token") or tok_cfg.get("pad_token")
    if pad_token is None:
        raise ValueError(f"No pad token for {model_dir}")
    pad_id = padding.get("pad_id", config.get("pad_token_id"))
    if pad_id is None:
        pad_id = tokenizer.token_to_id(pad_token)
    if pad_id is None:
        raise ValueError(f"No id for pad token {pad_token!r} in {model_dir}")
    tokenizer.enable_padding(
        direction=tok_cfg.get("padding_side") or padding.get("direction", "right"),
        pad_id=pad_id,
        pad_type_id=padding.get("pad_type_id", 0),
        pad_token=pad_token,
        pad_to_multiple_of=padding.get("pad_to_multiple_of"),
        length=None,
    )
    return tokenizer


def _session(onnx_path: Path, providers: Sequence[str] | None):
    import onnxruntime as ort

    available = ort.get_available_providers()
    wanted = list(providers) if providers else ["CPUExecutionProvider"]
    missing = [p for p in wanted if p not in available]
    if missing:
        raise ValueError(f"ONNX Runtime provider {missing[0]} is not available: {available}")
    options = ort.SessionOptions()
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(str(onnx_path), providers=wanted, sess_options=options)


def _batches(items: Sequence, size: int) -> Iterator[Sequence]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def _inputs(session, encodings) -> dict[str, np.ndarray]:
    names = {node.name for node in session.get_inputs()}
    feed = {"input_ids": np.array([e.ids for e in encodings], dtype=np.int64)}
    if "attention_mask" in names:
        feed["attention_mask"] = np.array([e.attention_mask for e in encodings], dtype=np.int64)
    if "token_type_ids" in names:
        feed["token_type_ids"] = np.array([e.type_ids for e in encodings], dtype=np.int64)
    return feed


def mean_pool(token_embeddings: np.ndarray, attention_mask: np.ndarray) -> np.ndarray:
    """Average of the token vectors the mask marks as real (float64 sum, as fastembed did)."""
    total = np.sum(
        token_embeddings, axis=1, where=attention_mask[:, :, np.newaxis].astype(bool),
        dtype=np.float64,
    )
    return total / np.maximum(np.sum(attention_mask, axis=1, keepdims=True), 1e-9)


def l2_normalize(vectors: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    norm = np.maximum(np.linalg.norm(vectors, ord=2, axis=1, keepdims=True), eps)
    return vectors / norm


class OnnxSentenceEmbedder:
    """Mean-pooled, L2-normalised sentence vectors (all-MiniLM-L6-v2 and similar)."""

    def __init__(self, model_name: str, cache_dir: str | None = None,
                 providers: Sequence[str] | None = None) -> None:
        onnx_path, folder = download_model(model_name, cache_dir)
        self._tokenizer = load_tokenizer(folder)
        self._session = _session(onnx_path, providers)

    def embed(self, texts: Iterable[str], batch_size: int = 32) -> list[np.ndarray]:
        items = list(texts)
        out: list[np.ndarray] = []
        for batch in _batches(items, batch_size):
            encodings = self._tokenizer.encode_batch(list(batch))
            feed = _inputs(self._session, encodings)
            hidden = self._session.run(None, feed)[0]
            pooled = l2_normalize(mean_pool(hidden, feed["attention_mask"]))
            out.extend(pooled.astype(hidden.dtype, copy=False))
        return out


class OnnxCrossEncoder:
    """Relevance score for (query, passage) pairs: the first logit of the model output."""

    def __init__(self, model_name: str, cache_dir: str | None = None,
                 providers: Sequence[str] | None = None) -> None:
        onnx_path, folder = download_model(model_name, cache_dir)
        self._tokenizer = load_tokenizer(folder)
        self._session = _session(onnx_path, providers)

    def rerank(self, query: str, passages: Sequence[str], batch_size: int = 64) -> list[float]:
        scores: list[float] = []
        for batch in _batches(list(passages), batch_size):
            encodings = self._tokenizer.encode_batch([(query, p) for p in batch])
            logits = self._session.run(None, _inputs(self._session, encodings))[0]
            scores.extend(float(v) for v in logits[:, 0])
        return scores
