"""T-D15: the API and worker no longer install fastembed or Pillow, and the in-house ONNX text
models do what fastembed did (pooling, normalisation, tokenizer set-up, cache lookup).

No real model is loaded here; the parity with the old vectors is in
tests/functional/test_d15_onnx_parity.py.
"""
import json
import tomllib
from pathlib import Path

import numpy as np
import pytest

from app.services import onnx_models as om

pytestmark = pytest.mark.unit

BACKEND = Path(__file__).resolve().parents[2]


def _runtime_closure() -> set[str]:
    """Names of every package the API image installs (base dependencies, no extras)."""
    packages = {p["name"]: p for p in tomllib.loads((BACKEND / "uv.lock").read_text())["package"]}
    todo, seen = ["case-compass-backend"], set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        todo += [d["name"] for d in packages[name].get("dependencies", [])]
    return seen


def test_runtime_image_has_neither_fastembed_nor_pillow():
    runtime = _runtime_closure()
    assert "onnxruntime" in runtime and "tokenizers" in runtime
    assert "fastembed" not in runtime
    assert "pillow" not in runtime


def test_pyproject_declares_the_onnx_stack_and_no_pillow_override():
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text())
    deps = " ".join(project["project"]["dependencies"])
    assert "onnxruntime" in deps and "tokenizers" in deps and "fastembed" not in deps
    assert "override-dependencies" not in project.get("tool", {}).get("uv", {})


def test_app_code_does_not_import_fastembed():
    hits = [str(p) for p in (BACKEND / "app").rglob("*.py")
            if "import fastembed" in p.read_text() or "from fastembed" in p.read_text()]
    assert hits == []


def test_mean_pool_ignores_padding_and_normalize_gives_unit_vectors():
    hidden = np.array([[[1.0, 0.0], [3.0, 0.0], [99.0, 99.0]]], dtype=np.float32)
    mask = np.array([[1, 1, 0]], dtype=np.int64)
    pooled = om.mean_pool(hidden, mask)
    assert pooled.dtype == np.float64 and pooled.tolist() == [[2.0, 0.0]]
    unit = om.l2_normalize(np.array([[3.0, 4.0], [0.0, 0.0]]))
    assert unit[0].tolist() == pytest.approx([0.6, 0.8]) and unit[1].tolist() == [0.0, 0.0]


def test_known_models_map_to_their_hub_repositories():
    emb = om.resolve_source("sentence-transformers/all-MiniLM-L6-v2")
    assert (emb.repo, emb.onnx_file) == ("Qdrant/all-MiniLM-L6-v2-onnx", "model.onnx")
    rr = om.resolve_source("Xenova/ms-marco-MiniLM-L-6-v2")
    assert (rr.repo, rr.onnx_file) == ("Xenova/ms-marco-MiniLM-L-6-v2", "onnx/model.onnx")
    other = om.resolve_source("someone/other-model")
    assert (other.repo, other.onnx_file) == ("someone/other-model", "onnx/model.onnx")


def _tokenizer_dir(tmp_path, **cfg):
    from tokenizers import Tokenizer, models, pre_tokenizers

    vocab = {"[PAD]": 0, "[UNK]": 1, "a": 2, "b": 3, "c": 4, "d": 5}
    tok = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.save(str(tmp_path / "tokenizer.json"))
    (tmp_path / "tokenizer_config.json").write_text(
        json.dumps({"model_max_length": 3, "pad_token": "[PAD]", **cfg}))
    (tmp_path / "special_tokens_map.json").write_text(
        json.dumps({"pad_token": "[PAD]", "unk_token": "[UNK]"}))
    return tmp_path


def test_tokenizer_truncates_to_the_limit_and_pads_to_the_longest_in_the_batch(tmp_path):
    tok = om.load_tokenizer(_tokenizer_dir(tmp_path))
    first, second = tok.encode_batch(["a b c d", "a"])
    assert first.ids == [2, 3, 4]  # truncated to model_max_length=3
    assert second.ids == [2, 0, 0] and second.attention_mask == [1, 0, 0]  # padded to batch max


def test_tokenizer_limit_is_the_stricter_of_the_two_config_keys(tmp_path):
    tok = om.load_tokenizer(_tokenizer_dir(tmp_path, max_length=2, model_max_length=10**30))
    assert tok.encode("a b c d").ids == [2, 3]


def test_tokenizer_without_a_usable_limit_is_refused(tmp_path):
    d = _tokenizer_dir(tmp_path, model_max_length=10**30)
    with pytest.raises(ValueError, match="max length"):
        om.load_tokenizer(d)


def test_download_prefers_the_local_copy_and_falls_back_to_the_network(tmp_path, monkeypatch):
    import huggingface_hub

    calls = []

    def fake_snapshot(**kw):
        calls.append(kw.get("local_files_only", False))
        if kw.get("local_files_only"):
            raise OSError("not cached")
        (tmp_path / "model.onnx").write_bytes(b"x")
        return str(tmp_path)

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot)
    onnx_path, folder = om.download_model("sentence-transformers/all-MiniLM-L6-v2", "c")
    assert calls == [True, False] and onnx_path == tmp_path / "model.onnx" and folder == tmp_path


def test_download_fails_clearly_when_the_repo_has_no_onnx_file(tmp_path, monkeypatch):
    import huggingface_hub

    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda **kw: str(tmp_path))
    with pytest.raises(FileNotFoundError, match="onnx/model.onnx"):
        om.download_model("someone/other-model")


class _FakeSession:
    """Stands in for onnxruntime.InferenceSession: token i of every text has vector [i, 1]."""

    def __init__(self, inputs=("input_ids", "attention_mask", "token_type_ids"), logits=False):
        self._inputs, self._logits, self.fed = inputs, logits, []

    def get_inputs(self):
        return [type("N", (), {"name": n})() for n in self._inputs]

    def run(self, _names, feed):
        self.fed.append(feed)
        ids = feed["input_ids"]
        if self._logits:
            return [np.stack([ids.sum(axis=1), np.zeros(len(ids))], axis=1).astype(np.float32)]
        hidden = np.stack([ids.astype(np.float32), np.ones_like(ids, dtype=np.float32)], axis=2)
        return [hidden]


def _embedder(tmp_path, session):
    emb = om.OnnxSentenceEmbedder.__new__(om.OnnxSentenceEmbedder)
    emb._tokenizer = om.load_tokenizer(_tokenizer_dir(tmp_path))
    emb._session = session
    return emb


def test_embedder_batches_pools_and_normalises(tmp_path):
    session = _FakeSession()
    vecs = _embedder(tmp_path, session).embed(["a b", "a b c", "b"], batch_size=2)
    assert len(vecs) == 3 and len(session.fed) == 2  # 3 texts, batches of 2
    assert {"input_ids", "attention_mask", "token_type_ids"} <= set(session.fed[0])
    for v in vecs:
        assert v.dtype == np.float32 and np.linalg.norm(v) == pytest.approx(1.0, abs=1e-6)
    # "b" alone: one real token with id 3 -> mean [3, 1] -> normalised
    assert vecs[2].tolist() == pytest.approx([3 / 10**0.5, 1 / 10**0.5], abs=1e-6)


def test_cross_encoder_scores_each_pair_with_the_first_logit(tmp_path):
    ce = om.OnnxCrossEncoder.__new__(om.OnnxCrossEncoder)
    ce._tokenizer = om.load_tokenizer(_tokenizer_dir(tmp_path, model_max_length=8))
    ce._session = _FakeSession(inputs=("input_ids", "attention_mask"), logits=True)
    scores = ce.rerank("a", ["b", "c", "d"], batch_size=2)
    assert len(scores) == 3 and all(isinstance(s, float) for s in scores)
    assert "token_type_ids" not in ce._session.fed[0]  # only the inputs the model declares
    assert scores[0] < scores[1] < scores[2]  # ids b=3 < c=4 < d=5 in the summed logit


def test_session_refuses_a_provider_that_is_not_installed(tmp_path):
    with pytest.raises(ValueError, match="CUDAExecutionProvider"):
        om._session(tmp_path / "m.onnx", ["CUDAExecutionProvider"])
