"""
Vector store factory.

Reads VECTOR_STORE from settings and returns the correct VectorStore instance.
To add a new backend: implement VectorStore, then add a branch here.
"""

from functools import lru_cache

from app.core.logging import get_logger
from app.services.vector_store.base import VectorStore

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_vector_store() -> VectorStore:
    """
    Return a cached VectorStore instance for the configured backend.
    Supported values for VECTOR_STORE: chroma
    """
    from app.core.config import get_settings

    settings = get_settings()
    backend = settings.vector_store.lower()

    logger.info(
        "vector_store.init",
        backend=backend,
        collection=settings.chroma_collection,
    )

    if backend == "chroma":
        from app.services.vector_store.chroma_store import ChromaStore

        return ChromaStore(
            host=settings.chroma_host,
            port=settings.chroma_port,
            collection_name=settings.chroma_collection,
        )

    raise ValueError(
        f"Unknown VECTOR_STORE='{settings.vector_store}'. "
        "Supported: chroma"
    )
