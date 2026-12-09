"""
Abstract base class for all LLM providers.

Adding a new provider:
  1. Create a new file, e.g. openai_provider.py
  2. Subclass LLMProvider and implement generate()
  3. Register it in factory.py
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LLMResponse:
    """Structured response returned by every LLM provider."""
    answer: str
    model: str
    provider: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    metadata: dict = field(default_factory=dict)


class LLMProvider(ABC):
    """
    Abstract interface that every LLM backend must implement.
    The RAG pipeline depends only on this interface — never on a
    specific provider implementation.
    """

    @abstractmethod
    async def generate(
        self,
        question: str,
        context: str,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """
        Generate an answer given a question and a pre-built context string.

        Args:
            question:      The user's question.
            context:       Formatted document excerpts as a single string.
            system_prompt: Optional override for the system instruction.

        Returns:
            LLMResponse with the answer and usage metadata.
        """

    @abstractmethod
    def is_ready(self) -> bool:
        """Return True if the provider is configured and ready to use."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable provider identifier, e.g. 'gemini'."""
