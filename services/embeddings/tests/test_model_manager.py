"""
Unit tests for ModelManager.
All actual model loading is mocked – no real downloads required.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _make_mock_sentence_transformer(dim: int = 768):
    """Return a mock SentenceTransformer that produces fixed-size embeddings."""
    mock = MagicMock()
    mock.encode.side_effect = lambda texts, **kw: np.ones(
        (len(texts), dim), dtype=np.float32
    )
    return mock


def _make_mock_hf_model(dim: int = 768):
    """Return mock (AutoModel, AutoTokenizer) pair."""
    import torch

    tokenizer = MagicMock()
    tokenizer.return_value = {
        "input_ids": torch.zeros((1, 10), dtype=torch.long),
        "attention_mask": torch.ones((1, 10), dtype=torch.long),
    }
    tokenizer.side_effect = lambda texts, **kw: {
        "input_ids": torch.zeros((len(texts), 10), dtype=torch.long),
        "attention_mask": torch.ones((len(texts), 10), dtype=torch.long),
    }

    model = MagicMock()
    # last_hidden_state shape: (batch, seq_len, dim)
    model.return_value.last_hidden_state = torch.ones(
        (1, 10, dim), dtype=torch.float32
    )
    model.side_effect = lambda **kw: MagicMock(
        last_hidden_state=torch.ones(
            (kw["input_ids"].shape[0], 10, dim), dtype=torch.float32
        )
    )
    return model, tokenizer


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestModelManagerListModels:
    def test_list_models_returns_all_registered(self):
        from models.model_manager import ModelManager, MODEL_REGISTRY

        mm = ModelManager(device="cpu")
        models = mm.list_models()
        assert len(models) == len(MODEL_REGISTRY)
        names = {m["name"] for m in models}
        assert "scibert" in names
        assert "bge" in names
        assert "sentence-bert" in names

    def test_list_models_includes_version_and_type(self):
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        for m in mm.list_models():
            assert "version" in m
            assert "type" in m
            assert "model_id" in m
            assert "loaded" in m

    def test_get_model_version_format(self):
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        version = mm.get_model_version("scibert")
        assert version.startswith("scibert-")


class TestModelManagerEmbedSentenceTransformer:
    """Tests for BGE / Sentence-BERT (sentence_transformer type)."""

    @patch("models.model_manager.SentenceTransformer", create=True)
    def test_embed_returns_768_dim_for_bge(self, MockST):
        from models.model_manager import ModelManager

        MockST.return_value = _make_mock_sentence_transformer(dim=768)
        with patch.dict(
            "sys.modules",
            {"sentence_transformers": MagicMock(SentenceTransformer=MockST)},
        ):
            mm = ModelManager(device="cpu")
            # Inject mock directly to avoid import resolution issues
            mm._models["bge"] = _make_mock_sentence_transformer(dim=768)
            result = mm.embed("deep learning for NLP", model_name="bge")
            assert isinstance(result, np.ndarray)
            assert result.shape == (768,)

    def test_embed_batch_returns_list_of_embeddings(self):
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        mm._models["bge"] = _make_mock_sentence_transformer(dim=768)
        texts = ["paper one", "paper two", "paper three"]
        results = mm.embed_batch(texts, model_name="bge")
        assert len(results) == 3
        for emb in results:
            assert isinstance(emb, np.ndarray)
            assert emb.shape == (768,)


class TestModelManagerEmbedHFAuto:
    """Tests for SciBERT (auto / HuggingFace path)."""

    def test_embed_returns_768_dim_for_scibert(self):
        import torch
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        mock_model, mock_tokenizer = _make_mock_hf_model(dim=768)
        mm._models["scibert"] = mock_model
        mm._tokenizers["scibert"] = mock_tokenizer

        result = mm.embed("attention mechanism in transformers", model_name="scibert")
        assert isinstance(result, np.ndarray)
        assert result.shape == (768,)

    def test_embed_batch_scibert(self):
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        mock_model, mock_tokenizer = _make_mock_hf_model(dim=768)
        mm._models["scibert"] = mock_model
        mm._tokenizers["scibert"] = mock_tokenizer

        texts = ["abstract one", "abstract two"]
        results = mm.embed_batch(texts, model_name="scibert")
        assert len(results) == 2
        for emb in results:
            assert emb.shape == (768,)


class TestModelManagerSimilarity:
    def test_identical_texts_have_similarity_one(self):
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        mm._models["bge"] = _make_mock_sentence_transformer(dim=768)
        # Both texts produce the same vector → cosine sim = 1.0
        score = mm.similarity("hello world", "hello world", model_name="bge")
        assert abs(score - 1.0) < 1e-5

    def test_similarity_is_between_minus_one_and_one(self):
        import torch
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        # Use two different fixed vectors
        mock = MagicMock()
        call_count = [0]

        def encode_side_effect(texts, **kw):
            call_count[0] += 1
            if call_count[0] == 1:
                return np.array([[1.0] + [0.0] * 767], dtype=np.float32)
            return np.array([[0.0, 1.0] + [0.0] * 766], dtype=np.float32)

        mock.encode.side_effect = encode_side_effect
        mm._models["bge"] = mock

        score = mm.similarity("text a", "text b", model_name="bge")
        assert -1.0 <= score <= 1.0

    def test_unknown_model_raises_value_error(self):
        from models.model_manager import ModelManager

        mm = ModelManager(device="cpu")
        with pytest.raises(ValueError, match="Unknown model"):
            mm.embed("test", model_name="nonexistent_model")
