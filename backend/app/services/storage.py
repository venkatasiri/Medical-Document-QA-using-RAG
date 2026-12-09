"""
Storage service abstraction.

All file I/O goes through this interface so the backend can later be
switched from local filesystem to S3, Azure Blob, GCS, etc. by
replacing only this module.
"""

import os
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


class StorageError(Exception):
    """Raised when a storage operation fails."""


class StorageService(ABC):
    """Abstract storage interface."""

    @abstractmethod
    async def save(self, data: bytes, filename: str) -> str:
        """
        Persist *data* under *filename*.
        Returns the storage path/key that can later be passed to load() or delete().
        """

    @abstractmethod
    async def load(self, path: str) -> bytes:
        """Return the raw bytes for the object at *path*."""

    @abstractmethod
    async def delete(self, path: str) -> None:
        """Remove the object at *path*. Silently succeeds if already missing."""

    @abstractmethod
    async def exists(self, path: str) -> bool:
        """Return True if the object exists."""

    @abstractmethod
    def get_absolute_path(self, path: str) -> Optional[str]:
        """
        Return an absolute filesystem path for the stored object if applicable.
        Returns None for non-filesystem backends (S3, etc.).
        """


class LocalStorageService(StorageService):
    """
    Stores files on the local filesystem inside *base_dir*.
    Each file is stored flat (no sub-directories) using its
    pre-generated safe filename.
    """

    def __init__(self, base_dir: str) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        logger.info("storage.local.initialized", base_dir=str(self.base_dir))

    def _full_path(self, path: str) -> Path:
        """
        Resolve *path* relative to base_dir and guard against traversal.
        Raises StorageError if the resolved path escapes base_dir.
        """
        resolved = (self.base_dir / path).resolve()
        # Prevent path traversal
        if not str(resolved).startswith(str(self.base_dir)):
            raise StorageError(f"Path traversal detected: {path!r}")
        return resolved

    async def save(self, data: bytes, filename: str) -> str:
        """Write *data* to base_dir/filename. Returns *filename* as the storage key."""
        dest = self._full_path(filename)
        try:
            dest.write_bytes(data)
            logger.info("storage.local.saved", filename=filename, size=len(data))
            return filename
        except OSError as exc:
            logger.error("storage.local.save_failed", filename=filename, error=str(exc))
            raise StorageError(f"Failed to save file {filename!r}: {exc}") from exc

    async def load(self, path: str) -> bytes:
        full = self._full_path(path)
        try:
            return full.read_bytes()
        except FileNotFoundError as exc:
            raise StorageError(f"File not found: {path!r}") from exc
        except OSError as exc:
            raise StorageError(f"Failed to read file {path!r}: {exc}") from exc

    async def delete(self, path: str) -> None:
        full = self._full_path(path)
        try:
            full.unlink(missing_ok=True)
            logger.info("storage.local.deleted", path=path)
        except OSError as exc:
            logger.warning("storage.local.delete_failed", path=path, error=str(exc))
            # Do not raise — callers treat a missing file as acceptable during cleanup

    async def exists(self, path: str) -> bool:
        try:
            return self._full_path(path).exists()
        except StorageError:
            return False

    def get_absolute_path(self, path: str) -> Optional[str]:
        try:
            return str(self._full_path(path))
        except StorageError:
            return None


def make_storage_filename(document_id: str, extension: str) -> str:
    """
    Generate a safe storage filename from a document UUID and file extension.
    Example: "550e8400-e29b-41d4-a716-446655440000.pdf"
    """
    ext = extension.lower().lstrip(".")
    return f"{document_id}.{ext}"


# ── Singleton factory ────────────────────────────────────────────

_storage_instance: Optional[LocalStorageService] = None


def get_storage_service() -> LocalStorageService:
    """Return the application-wide storage service instance."""
    global _storage_instance
    if _storage_instance is None:
        from app.core.config import get_settings
        settings = get_settings()
        _storage_instance = LocalStorageService(settings.upload_dir)
    return _storage_instance
