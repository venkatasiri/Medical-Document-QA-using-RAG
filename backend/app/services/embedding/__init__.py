"""
Embedding service package.

Public API:
    get_embedding_provider() -> EmbeddingProvider
        Returns the singleton embedding provider for the configured backend.
"""

from app.services.embedding.factory import get_embedding_provider

__all__ = ["get_embedding_provider"]
