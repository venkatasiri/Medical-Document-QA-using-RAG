"""
Base classes for document extraction.

All parsers return a list of PageContent objects, one per page/logical unit.
This normalised output feeds directly into the cleaning and chunking stages.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PageContent:
    """
    Represents the extracted content of a single page or logical unit.

    Attributes:
        page_number: 1-based page number (1 for single-page docs like images).
        text: Raw extracted text for this page.
        metadata: Arbitrary extra data (image dimensions, OCR confidence, etc.).
    """
    page_number: int
    text: str
    metadata: dict = field(default_factory=dict)


class DocumentParser(ABC):
    """Abstract base class for all document parsers."""

    @abstractmethod
    def can_handle(self, file_type: str, mime_type: str) -> bool:
        """Return True if this parser can handle the given file type."""

    @abstractmethod
    def extract(self, file_bytes: bytes, filename: str) -> list[PageContent]:
        """
        Extract text from file_bytes.

        Args:
            file_bytes: Raw bytes of the uploaded file.
            filename: Original filename (used for extension detection).

        Returns:
            List of PageContent objects, one per page/logical unit.

        Raises:
            ExtractionError: If extraction fails unrecoverably.
        """


class ExtractionError(Exception):
    """Raised when document extraction fails."""
