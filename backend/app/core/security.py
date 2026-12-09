"""
Security utilities: filename sanitization, file type validation, CORS helpers.
"""

import os
import re
import unicodedata
from pathlib import Path

# ── Allowed file types ────────────────────────────────────────────────────────
ALLOWED_EXTENSIONS = {
    # Documents
    ".pdf", ".docx", ".txt",
    # Images (OCR support)
    ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".webp",
}

ALLOWED_MIME_TYPES = {
    # Documents
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    # Images
    "image/png",
    "image/jpeg",
    "image/tiff",
    "image/bmp",
    "image/webp",
    "image/gif",
    # Generic fallback (browsers send this for unknown types)
    "application/octet-stream",
}

# Extensions that are document types (not images)
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".txt"}

# Extensions that are image types
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".webp"}

# Human-readable list for error messages
ALLOWED_EXTENSIONS_DISPLAY = ", ".join(sorted(ALLOWED_EXTENSIONS))


def sanitize_filename(filename: str) -> str:
    """
    Sanitize an uploaded filename to prevent path traversal and injection.
    Returns a safe ASCII filename.
    """
    filename = unicodedata.normalize("NFKD", filename)
    filename = filename.encode("ascii", "ignore").decode("ascii")
    filename = os.path.basename(filename)
    filename = re.sub(r"[^\w\s\-.]", "", filename)
    filename = re.sub(r"\s+", "_", filename).strip("._")
    name, ext = os.path.splitext(filename)
    name = name[:100]
    filename = f"{name}{ext}"
    if not filename or filename == ext:
        filename = f"upload{ext}"
    return filename


def validate_file_extension(filename: str) -> bool:
    """Return True if the file extension is in the allowed set."""
    ext = Path(filename).suffix.lower()
    return ext in ALLOWED_EXTENSIONS


def validate_file_size(size_bytes: int, max_bytes: int) -> bool:
    """Return True if the file is within the allowed size."""
    return 0 < size_bytes <= max_bytes


def get_file_extension(filename: str) -> str:
    """Return the lowercase file extension including the dot."""
    return Path(filename).suffix.lower()


def is_image_file(filename: str) -> bool:
    """Return True if the file is an image (will be processed via OCR)."""
    return Path(filename).suffix.lower() in IMAGE_EXTENSIONS
