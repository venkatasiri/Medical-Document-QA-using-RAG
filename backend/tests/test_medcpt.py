"""
Unit tests for MedCPTEmbeddingProvider (FEAT-003).

All 10 tests run WITHOUT downloading real models.
torch itself is NOT mocked — real tensors are used wherever the provider
does tensor arithmetic.  Only AutoTokenizer/AutoModel calls are mocked
via unittest.mock.patch so no network access is required.
"""

import math
import os
from unittest.mock import MagicMock, patch

import pytest
import torch

# ---------------------------------------------------------------------------
# Import the class under test
# ---------------------------------------------------------------------------
from app.services.embedding.medcpt_provider import MedCPTEmbeddingProvider


# ---------------------------------------------------------------------------
# Helper: make a fresh provider instance (no model loaded)
# ---------------------------------------------------------------------------

def make_provider() -> MedCPTEmbeddingProvider:
    return MedCPTEmbeddingProvider(
        "ncbi/MedCPT-Article-Encoder",
        "ncbi/MedCPT-Query-Encoder",
        "",
        "",
        "cpu",
    )


# ---------------------------------------------------------------------------
# Helper: build mock tokenizer + mock model that emit real torch tensors
# ---------------------------------------------------------------------------

def _make_mock_tokenizer(batch_size: int = 1):
    """Return a callable mock that produces a dict of real PT tensors."""
    tok = MagicMock()
    tok.return_value = {
        "input_ids": torch.zeros(batch_size, 4, dtype=torch.long),
        "attention_mask": torch.ones(batch_size, 4, dtype=torch.long),
    }
    return tok


def _make_mock_model(batch_size: int = 1):
    """
    Return a mock model whose forward call yields last_hidden_state of
    shape (batch_size, seq_len, 768) — real zeros tensor.

    Also makes model.parameters() return an iterator over a single CPU tensor
    so next(model.parameters()).device == device('cpu') works.
    """
    model = MagicMock()
    # Make parameters() return an iterator with one real CPU tensor
    model.parameters.return_value = iter([torch.zeros(1)])
    # Forward pass returns an object with last_hidden_state
    output = MagicMock()
    output.last_hidden_state = torch.zeros(batch_size, 4, 768)
    model.return_value = output
    return model


# ---------------------------------------------------------------------------
# Test 1 — dimension()
# ---------------------------------------------------------------------------

def test_dimension_returns_768():
    p = make_provider()
    assert p.dimension() == 768


# ---------------------------------------------------------------------------
# Test 2 — provider_name
# ---------------------------------------------------------------------------

def test_provider_name():
    p = make_provider()
    assert p.provider_name == "huggingface_medcpt"


# ---------------------------------------------------------------------------
# Test 3 — is_ready() True when transformers + torch installed
# ---------------------------------------------------------------------------

def test_is_ready_true_when_transformers_installed():
    """
    Patch builtins.__import__ so that importing transformers and torch
    succeeds (they ARE installed in this environment, but we patch anyway
    to make the test hermetic).
    """
    p = make_provider()
    original_import = __builtins__.__import__ if hasattr(__builtins__, "__import__") else __import__

    import builtins
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        return real_import(name, *args, **kwargs)

    with patch("builtins.__import__", side_effect=fake_import):
        assert p.is_ready() is True


# ---------------------------------------------------------------------------
# Test 4 — is_ready() False when transformers missing
# ---------------------------------------------------------------------------

def test_is_ready_false_when_transformers_missing():
    """
    Simulate ImportError for transformers inside is_ready().
    Patch the import inside the method by temporarily making
    'import transformers' raise ImportError.
    """
    p = make_provider()

    import builtins
    real_import = builtins.__import__

    def import_that_blocks_transformers(name, *args, **kwargs):
        if name == "transformers":
            raise ImportError("transformers not installed (mocked)")
        return real_import(name, *args, **kwargs)

    with patch("builtins.__import__", side_effect=import_that_blocks_transformers):
        assert p.is_ready() is False


# ---------------------------------------------------------------------------
# Test 5 — embed_text() returns List[float] of length 768
# ---------------------------------------------------------------------------

def test_embed_text_returns_list_of_float():
    p = make_provider()

    mock_tok = _make_mock_tokenizer(batch_size=1)
    mock_mdl = _make_mock_model(batch_size=1)

    with patch.object(p, "_load_query_model", return_value=None):
        p._query_tokenizer = mock_tok
        p._query_model = mock_mdl
        result = p.embed_text("test query")

    assert isinstance(result, list), "embed_text must return a list"
    assert len(result) == 768, f"Expected 768 floats, got {len(result)}"
    assert isinstance(result[0], float), "Elements must be float"


# ---------------------------------------------------------------------------
# Test 6 — embed_documents() returns List[List[float]], each 768-dim
# ---------------------------------------------------------------------------

def test_embed_documents_returns_list_of_list():
    p = make_provider()

    mock_tok = _make_mock_tokenizer(batch_size=2)
    mock_mdl = _make_mock_model(batch_size=2)

    with patch.object(p, "_load_article_model", return_value=None):
        p._article_tokenizer = mock_tok
        p._article_model = mock_mdl
        result = p.embed_documents(["text one", "text two"])

    assert isinstance(result, list), "embed_documents must return a list"
    assert len(result) == 2, "Must have one embedding per document"
    assert len(result[0]) == 768
    assert isinstance(result[0][0], float)


# ---------------------------------------------------------------------------
# Test 7 — embed_documents() uses article model, NOT query model
# ---------------------------------------------------------------------------

def test_embed_documents_uses_article_model():
    p = make_provider()

    mock_load_article = MagicMock()
    mock_load_query = MagicMock()

    # After _load_article_model is called, tokenizer/model must be set
    def side_load_article():
        p._article_tokenizer = _make_mock_tokenizer(batch_size=1)
        p._article_model = _make_mock_model(batch_size=1)

    mock_load_article.side_effect = side_load_article

    with patch.object(p, "_load_article_model", mock_load_article), \
         patch.object(p, "_load_query_model", mock_load_query):
        p.embed_documents(["x"])

    mock_load_article.assert_called_once()
    mock_load_query.assert_not_called()


# ---------------------------------------------------------------------------
# Test 8 — embed_text() uses query model, NOT article model
# ---------------------------------------------------------------------------

def test_embed_text_uses_query_model():
    p = make_provider()

    mock_load_article = MagicMock()
    mock_load_query = MagicMock()

    def side_load_query():
        p._query_tokenizer = _make_mock_tokenizer(batch_size=1)
        p._query_model = _make_mock_model(batch_size=1)

    mock_load_query.side_effect = side_load_query

    with patch.object(p, "_load_article_model", mock_load_article), \
         patch.object(p, "_load_query_model", mock_load_query):
        p.embed_text("x")

    mock_load_query.assert_called_once()
    mock_load_article.assert_not_called()


# ---------------------------------------------------------------------------
# Test 9 — embed_documents() respects batch size of 32 (ceil(70/32) == 3)
# ---------------------------------------------------------------------------

def test_embed_documents_batch_size_respected():
    p = make_provider()

    # The mock model must dynamically adjust its output to match the actual
    # batch passed.  We track call count via a counter.
    forward_call_count = 0

    class DynamicMockModel:
        """Mimics a torch Module enough for _encode() to work."""

        def parameters(self):  # noqa: D401
            return iter([torch.zeros(1)])

        def __call__(self, **kwargs):
            nonlocal forward_call_count
            forward_call_count += 1
            # Determine actual batch size from input_ids
            batch_size = kwargs["input_ids"].shape[0]
            output = MagicMock()
            output.last_hidden_state = torch.zeros(batch_size, 4, 768)
            return output

    class DynamicMockTokenizer:
        """Mimics a HuggingFace tokenizer call."""

        def __call__(self, texts, **kwargs):
            batch_size = len(texts)
            return {
                "input_ids": torch.zeros(batch_size, 4, dtype=torch.long),
                "attention_mask": torch.ones(batch_size, 4, dtype=torch.long),
            }

    with patch.object(p, "_load_article_model", return_value=None):
        p._article_tokenizer = DynamicMockTokenizer()
        p._article_model = DynamicMockModel()
        texts = [f"doc {i}" for i in range(70)]
        result = p.embed_documents(texts)

    expected_calls = math.ceil(70 / 32)  # == 3
    assert forward_call_count == expected_calls, (
        f"Expected {expected_calls} forward calls for 70 texts with batch_size=32, "
        f"got {forward_call_count}"
    )
    assert len(result) == 70


# ---------------------------------------------------------------------------
# Test 10 — factory returns MedCPTEmbeddingProvider when configured
# ---------------------------------------------------------------------------

def test_factory_returns_medcpt_provider_when_configured():
    import os
    from app.core.config import get_settings
    from app.services.embedding.factory import get_embedding_provider

    original_provider = os.environ.get("EMBEDDING_PROVIDER")
    try:
        os.environ["EMBEDDING_PROVIDER"] = "huggingface_medcpt"
        # Must clear both caches: settings reads env var, factory uses settings
        get_settings.cache_clear()
        get_embedding_provider.cache_clear()
        result = get_embedding_provider()
        assert isinstance(result, MedCPTEmbeddingProvider), (
            f"Expected MedCPTEmbeddingProvider, got {type(result)}"
        )
    finally:
        # Restore original env var and caches
        if original_provider is None:
            os.environ.pop("EMBEDDING_PROVIDER", None)
        else:
            os.environ["EMBEDDING_PROVIDER"] = original_provider
        get_settings.cache_clear()
        get_embedding_provider.cache_clear()
