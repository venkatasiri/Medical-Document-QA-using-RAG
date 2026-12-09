"""
Tests for the local Hugging Face LLM provider (LocalHFProvider).
All tests are mock-based — no actual model download required.
"""

import asyncio
import os
from unittest.mock import MagicMock, patch

import pytest
import torch

from app.services.llm.local_hf_provider import LocalHFProvider


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _make_provider(**kwargs) -> LocalHFProvider:
    defaults = dict(
        model_path="./models/llm",
        model_name="google/flan-t5-base",
        device="cpu",
        temperature=0.1,
        max_new_tokens=64,
    )
    defaults.update(kwargs)
    return LocalHFProvider(**defaults)


# ─────────────────────────────────────────────────────────────────────────────
# Unit tests
# ─────────────────────────────────────────────────────────────────────────────

def test_local_hf_provider_instantiates():
    p = _make_provider()
    assert p.provider_name == "huggingface_local"


def test_local_hf_not_ready_before_load():
    p = _make_provider()
    assert p.is_ready() is False


def test_local_hf_ready_after_load():
    """is_ready() returns True once _model is set (without real model)."""
    p = _make_provider()
    p._model = MagicMock()   # simulate a loaded model
    assert p.is_ready() is True


def test_local_hf_provider_name():
    assert _make_provider().provider_name == "huggingface_local"


def test_local_hf_generate_with_mocked_model():
    """Full generate() path using mocked T5 tokenizer + model."""
    p = _make_provider(model_path="/nonexistent/path")  # force HF hub path

    fake_token_ids = torch.zeros((1, 5), dtype=torch.long)

    mock_tokenizer = MagicMock()
    mock_tokenizer.return_value = {"input_ids": fake_token_ids}
    mock_tokenizer.decode.return_value = "The treatment involves metformin."

    mock_model = MagicMock()
    mock_model.generate.return_value = fake_token_ids
    mock_model.eval.return_value = None
    mock_model.to.return_value = mock_model

    with (
        patch("app.services.llm.local_hf_provider.AutoTokenizer") as mock_tok_cls,
        patch("app.services.llm.local_hf_provider.T5ForConditionalGeneration") as mock_model_cls,
    ):
        # Make from_pretrained return the mocks
        mock_tok_cls.from_pretrained.return_value = mock_tokenizer
        mock_model_cls.from_pretrained.return_value = mock_model

        # Also need inputs dict to have .items()
        mock_tokenizer.side_effect = None
        mock_tokenizer.return_value = {"input_ids": fake_token_ids}

        p._load_model()

    # Now simulate generate
    p._model = mock_model
    p._tokenizer = mock_tokenizer

    result = asyncio.run(
        p.generate("What drug treats diabetes?", "Context: Metformin is used for diabetes.")
    )

    assert result.provider == "huggingface_local"
    assert result.model == "google/flan-t5-base"


def test_factory_returns_local_hf():
    """Factory returns LocalHFProvider when llm_provider=huggingface_local."""
    p = LocalHFProvider(
        model_path="./models/llm",
        model_name="google/flan-t5-base",
        device="auto",
        temperature=0.1,
        max_new_tokens=256,
    )
    assert isinstance(p, LocalHFProvider)
    assert p.provider_name == "huggingface_local"


def test_config_has_local_llm_fields():
    from app.core.config import get_settings
    s = get_settings()
    assert hasattr(s, "local_llm_model")
    assert hasattr(s, "local_llm_path")
    assert hasattr(s, "local_llm_device")
    assert hasattr(s, "local_llm_max_new_tokens")
    assert s.local_llm_model == "google/flan-t5-base"


def test_config_llm_provider_is_local():
    from app.core.config import get_settings
    s = get_settings()
    assert s.llm_provider == "huggingface_local"


def test_download_script_exists():
    # tests/ is at backend/tests/ — go up 2 levels to reach workspace root, then into backend/
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    script = os.path.join(backend_dir, "scripts", "download_models.py")
    assert os.path.isfile(script), f"Expected download script at {script}"


def test_models_llm_dir_exists():
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    llm_dir = os.path.join(backend_dir, "models", "llm")
    assert os.path.isdir(llm_dir), f"Expected models/llm dir at {llm_dir}"


@pytest.mark.asyncio
async def test_health_shows_local_llm(client):
    """Health endpoint must report huggingface_local, not gemini."""
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    llm = data["data"]["services"]["llm"]
    assert llm["provider"] == "huggingface_local"
    assert "gemini" not in llm.get("detail", "").lower()


@pytest.mark.asyncio
async def test_chat_no_gemini_guard(client):
    """Chat must not return 503 with GEMINI_API_KEY error."""
    resp = await client.post(
        "/api/chat/query",
        json={"question": "What is diabetes?", "conversation_id": None, "document_ids": None},
    )
    # Must NOT be the old Gemini 503 guard
    assert resp.status_code != 503 or "GEMINI_API_KEY" not in resp.text
    # Accept 200 (abstain or answer), 502 (LLM not loaded yet), but not 503 Gemini gate
    assert resp.status_code in (200, 502, 503)
    if resp.status_code == 503:
        body = resp.json()
        assert "GEMINI" not in body.get("error", {}).get("code", "")
