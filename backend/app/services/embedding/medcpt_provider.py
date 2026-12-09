"""
MedCPT dual-encoder embedding provider.

Uses two separate Hugging Face models:
  - ncbi/MedCPT-Article-Encoder  →  for indexing document chunks
  - ncbi/MedCPT-Query-Encoder    →  for encoding user queries

Both models produce 768-dimensional CLS-token embeddings, L2-normalised.

Models are loaded lazily on first use — __init__ never imports torch or
transformers, so the provider is safe to construct during startup before
the heavy libraries are needed.
"""

import os
from typing import Optional

from app.core.logging import get_logger
from app.services.embedding.base import EmbeddingProvider

logger = get_logger(__name__)

_EXPECTED_DIM = 768
_BATCH_SIZE = 32


class MedCPTEmbeddingProvider(EmbeddingProvider):
    """
    Embedding provider backed by the MedCPT dual-encoder models.

    Article Encoder encodes documents (embed_documents).
    Query  Encoder encodes user queries (embed_text).
    Models are loaded lazily on first use.
    """

    def __init__(
        self,
        article_model_name: str,
        query_model_name: str,
        article_path: str,
        query_path: str,
        device: str = "auto",
    ) -> None:
        self.article_model_name = article_model_name
        self.query_model_name = query_model_name
        self.article_path = article_path
        self.query_path = query_path
        self.device = device

        # Lazy handles — None until first use
        self._article_tokenizer = None
        self._article_model = None
        self._query_tokenizer = None
        self._query_model = None

    # ── Device helpers ────────────────────────────────────────────────────────

    def _device_map(self) -> dict:
        """
        Return kwargs for AutoModel.from_pretrained().

        On CPU-only machines, device_map is not needed.
        """
        import torch
        resolved = "cuda" if torch.cuda.is_available() else "cpu"
        if resolved == "cpu":
            return {}  # plain CPU load — no device_map needed
        return {"device_map": resolved}

    # ── Lazy model loading ────────────────────────────────────────────────────

    def _resolve_load_path(self, local_path: str, remote_name: str) -> str:
        """
        Return the local path if the model has been downloaded there,
        otherwise fall back to the Hugging Face Hub model name.
        """
        if local_path and os.path.isdir(local_path) and os.path.exists(
            os.path.join(local_path, "config.json")
        ):
            return local_path
        return remote_name

    def _load_article_model(self) -> None:
        """Load the Article Encoder tokenizer and model if not already loaded."""
        if self._article_model is None:
            from transformers import AutoModel, AutoTokenizer
            import torch

            load_path = self._resolve_load_path(
                self.article_path, self.article_model_name
            )
            logger.info("medcpt.article_model_loading", load_path=load_path)
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self._article_tokenizer = AutoTokenizer.from_pretrained(load_path)
            self._article_model = AutoModel.from_pretrained(load_path)
            self._article_model.to(device)
            self._article_model.eval()
            logger.info("[MODEL] MedCPT Article Encoder loaded", device=device)

    def _load_query_model(self) -> None:
        """Load the Query Encoder tokenizer and model if not already loaded."""
        if self._query_model is None:
            from transformers import AutoModel, AutoTokenizer
            import torch

            load_path = self._resolve_load_path(
                self.query_path, self.query_model_name
            )
            logger.info("medcpt.query_model_loading", load_path=load_path)
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self._query_tokenizer = AutoTokenizer.from_pretrained(load_path)
            self._query_model = AutoModel.from_pretrained(load_path)
            self._query_model.to(device)
            self._query_model.eval()
            logger.info("[MODEL] MedCPT Query Encoder loaded", device=device)

    # ── Core encoding logic ───────────────────────────────────────────────────

    def _encode(self, tokenizer, model, texts: list[str]) -> list[list[float]]:
        """
        Tokenize *texts*, run inference, extract CLS token, L2-normalise.

        Returns list[list[float]] with shape (len(texts), 768).
        """
        import torch
        import torch.nn.functional as F

        inputs = tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )

        # Move tensors to the same device as the model weights
        model_device = next(model.parameters()).device
        inputs = {k: v.to(model_device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = model(**inputs)

        # CLS token is the first token position
        hidden = outputs.last_hidden_state[:, 0, :]  # shape: (batch, dim)

        # Validate dimension
        if hidden.shape[1] != _EXPECTED_DIM:
            raise ValueError(
                f"Unexpected embedding dimension {hidden.shape[1]}; "
                f"expected {_EXPECTED_DIM}. "
                "Check that the correct MedCPT model is loaded."
            )

        # L2-normalise so cosine similarity == dot product
        normalised = F.normalize(hidden, p=2, dim=1)

        return normalised.cpu().numpy().tolist()

    # ── EmbeddingProvider interface ───────────────────────────────────────────

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a list of document chunks using the Article Encoder.

        Processes texts in batches of 32 to control memory usage.
        Returns list[list[float]] with one 768-dim vector per text.
        """
        self._load_article_model()

        results: list[list[float]] = []
        for i in range(0, len(texts), _BATCH_SIZE):
            batch = texts[i : i + _BATCH_SIZE]
            results.extend(
                self._encode(self._article_tokenizer, self._article_model, batch)
            )
        return results

    def embed_text(self, text: str) -> list[float]:
        """
        Embed a single user query using the Query Encoder.

        Returns a single 768-dim float vector.
        """
        self._load_query_model()
        return self._encode(self._query_tokenizer, self._query_model, [text])[0]

    def dimension(self) -> int:
        """Return the embedding dimension — constant 768, no model load required."""
        return _EXPECTED_DIM

    @property
    def provider_name(self) -> str:
        return "huggingface_medcpt"

    def is_ready(self) -> bool:
        """Return True if transformers and torch are importable."""
        try:
            import torch  # noqa: F401
            import transformers  # noqa: F401

            return True
        except ImportError:
            return False
