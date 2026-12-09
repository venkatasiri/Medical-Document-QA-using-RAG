"""
Abstract base class and shared data types for all vector store backends.

Adding a new backend:
  1. Create a new file, e.g. pinecone_store.py
  2. Subclass VectorStore and implement all abstract methods
  3. Register it in factory.py
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SearchResult:
    """A single chunk returned by a vector similarity search."""

    chunk_id: str
    document_id: str
    score: float
    text: str
    metadata: dict = field(default_factory=dict)


class VectorStore(ABC):
    """
    Abstract interface that every vector store backend must implement.
    The RAG pipeline depends only on this interface — never on a
    specific backend implementation.
    """

    @abstractmethod
    async def add_chunks(self, chunks_data: list[dict]) -> int:
        """
        Upsert a list of chunk dicts into the store.

        Each dict must contain at minimum:
            id         – unique chunk identifier (str)
            document   – document_id (str)
            text       – chunk text (str)
            embedding  – list[float] vector
            metadata   – dict of arbitrary metadata

        Returns the number of chunks successfully upserted.
        """

    @abstractmethod
    async def search(
        self,
        query_embedding: list[float],
        top_k: int,
        filter_doc_ids: Optional[list[str]] = None,
    ) -> list[SearchResult]:
        """
        Perform a nearest-neighbour search using the provided embedding.

        Args:
            query_embedding: Dense vector for the user question.
            top_k:           Maximum number of results to return.
            filter_doc_ids:  If provided, restrict results to these document IDs.

        Returns:
            List of SearchResult ordered by descending relevance score.
        """

    @abstractmethod
    async def delete_document(self, document_id: str) -> int:
        """
        Remove all vectors belonging to the given document.

        Returns the number of vectors deleted (may be 0 if the backend
        does not report an exact count).
        """

    @abstractmethod
    async def count(self) -> int:
        """Return the total number of vectors currently in the store."""

    @abstractmethod
    async def is_ready(self) -> bool:
        """Return True if the backend is reachable and ready to serve queries."""
