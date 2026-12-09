"""
Sentence Transformers embedding provider.

Uses the sentence-transformers library to generate local embeddings.
No external API key is required.

Install: pip install sentence-transformers
"""

from app.core.logging import get_logger
from app.services.embedding.base import EmbeddingProvider

logger = get_logger(__name__)

# Known dimension for the default model — avoids loading the model just for dimension()
_KNOWN_DIMENSIONS: dict[str, int] = {
    "all-MiniLM-L6-v2": 384,
    "all-MiniLM-L12-v2": 384,
    "all-mpnet-base-v2": 768,
    "multi-qa-MiniLM-L6-cos-v1": 384,
}


class SentenceTransformerProvider(EmbeddingProvider):
    """
    Embedding provider backed by the sentence-transformers library.

    The model is loaded lazily on first use — __init__ never imports
    or instantiates the heavy SentenceTransformer object.
    """

    def __init__(self, model_name: str) -> None:
        self._model_name = model_name
        self._model = None  # lazily loaded

    # ── Lazy loading ──────────────────────────────────────────────────────────

    def _load_model(self) -> None:
        """Load the SentenceTransformer model the first time it is needed."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError:
                raise RuntimeError(
                    "sentence-transformers is not installed. "
                    "Run: pip install sentence-transformers"
                )
            logger.info("embedding.model_loading", model=self._model_name)
            self._model = SentenceTransformer(self._model_name)
            logger.info(
                "embedding.model_loaded",
                model=self._model_name,
                dimension=self._model.get_sentence_embedding_dimension(),
            )

    # ── EmbeddingProvider interface ───────────────────────────────────────────

    def embed_text(self, text: str) -> list[float]:
        """Embed a single string. Returns a list[float] vector."""
        self._load_model()
        vector = self._model.encode(text, convert_to_numpy=True)
        return vector.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Batch-embed a list of strings. Returns list[list[float]]."""
        self._load_model()
        vectors = self._model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        return [v.tolist() for v in vectors]

    def dimension(self) -> int:
        """
        Return the embedding dimension for the configured model.

        Uses a lookup table for known models to avoid loading the model
        at import time. Falls back to loading the model for unknown models.
        """
        if self._model_name in _KNOWN_DIMENSIONS:
            return _KNOWN_DIMENSIONS[self._model_name]
        # Unknown model — load it and ask
        self._load_model()
        return self._model.get_sentence_embedding_dimension()

    @property
    def provider_name(self) -> str:
        return "sentence_transformers"

    def is_ready(self) -> bool:
        """Return True if sentence-transformers is importable."""
        try:
            import sentence_transformers  # noqa: F401
            return True
        except ImportError:
            return False
