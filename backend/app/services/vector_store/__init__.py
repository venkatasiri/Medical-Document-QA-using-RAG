"""
Vector store service package.

Public API:
    SearchResult   – dataclass representing a single search hit
    get_vector_store – factory returning the configured VectorStore instance
"""

from app.services.vector_store.base import SearchResult, VectorStore
from app.services.vector_store.factory import get_vector_store

__all__ = ["SearchResult", "VectorStore", "get_vector_store"]
