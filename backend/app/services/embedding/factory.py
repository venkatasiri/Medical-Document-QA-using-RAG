"""
Embedding provider factory.

Reads EMBEDDING_PROVIDER from settings and returns the correct
EmbeddingProvider instance. Uses lru_cache so the (potentially heavy)
model is only loaded once per process.

To add a new provider: implement EmbeddingProvider, then add a branch here.
"""

from functools import lru_cache

from app.core.logging import get_logger
from app.services.embedding.base import EmbeddingProvider

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    """
    Return a cached EmbeddingProvider instance for the configured backend.
    Supported values for EMBEDDING_PROVIDER: sentence_transformers, huggingface_medcpt
    """
    from app.core.config import get_settings
    settings = get_settings()

    provider = settings.embedding_provider.lower()
    logger.info(
        "embedding.provider_init",
        provider=provider,
        model=settings.embedding_model,
    )

    if provider == "sentence_transformers":
        from app.services.embedding.sentence_transformer_provider import (
            SentenceTransformerProvider,
        )
        return SentenceTransformerProvider(settings.embedding_model)

    elif provider == "huggingface_medcpt":
        from app.services.embedding.medcpt_provider import MedCPTEmbeddingProvider

        return MedCPTEmbeddingProvider(
            article_model_name=settings.medcpt_article_model,
            query_model_name=settings.medcpt_query_model,
            article_path=settings.medcpt_article_path,
            query_path=settings.medcpt_query_path,
            device=settings.medcpt_device,
        )

    raise ValueError(
        f"Unknown EMBEDDING_PROVIDER='{settings.embedding_provider}'. "
        "Supported: sentence_transformers, huggingface_medcpt"
    )
