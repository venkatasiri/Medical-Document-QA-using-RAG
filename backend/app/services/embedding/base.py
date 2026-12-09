"""
Abstract base class for all embedding providers.

Adding a new provider:
  1. Create a new file, e.g. openai_embedding_provider.py
  2. Subclass EmbeddingProvider and implement embed_text(), embed_documents(), dimension()
  3. Register it in factory.py
"""

from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    """
    Abstract interface that every embedding backend must implement.
    The RAG pipeline depends only on this interface — never on a
    specific provider implementation.
    """

    @abstractmethod
    def embed_text(self, text: str) -> list[float]:
        """
        Embed a single string into a dense float vector.

        Args:
            text: The input string to embed.

        Returns:
            A list of floats representing the embedding vector.
        """

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a batch of strings into dense float vectors.

        Args:
            texts: A list of input strings to embed.

        Returns:
            A list of embedding vectors, one per input string.
        """

    @abstractmethod
    def dimension(self) -> int:
        """
        Return the embedding vector dimension for the configured model.

        Returns:
            The integer size of each embedding vector produced by this provider.
        """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable provider identifier, e.g. 'sentence_transformers'."""

    def is_ready(self) -> bool:
        """
        Return True if the provider is configured and ready to use.
        Subclasses may override to perform a real availability check.
        """
        return True
