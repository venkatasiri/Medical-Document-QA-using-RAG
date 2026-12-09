"""
Image extractor using Tesseract OCR via pytesseract + Pillow.

Supports: PNG, JPG, JPEG, TIFF, BMP, WEBP, GIF
Each image file is treated as a single page (page_number=1).
"""

import io
import os

from app.core.logging import get_logger
from app.pipeline.extraction.base import DocumentParser, ExtractionError, PageContent

logger = get_logger(__name__)

# Tesseract installation path on Windows
TESSERACT_WIN_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

IMAGE_FILE_TYPES = {"png", "jpg", "jpeg", "tiff", "tif", "bmp", "webp", "gif"}
IMAGE_MIME_TYPES = {
    "image/png", "image/jpeg", "image/tiff", "image/bmp",
    "image/webp", "image/gif", "image/x-tiff",
}


class ImageExtractor(DocumentParser):
    """Runs Tesseract OCR on image files to extract text."""

    def can_handle(self, file_type: str, mime_type: str) -> bool:
        return (
            file_type.lower() in IMAGE_FILE_TYPES
            or any(m in mime_type for m in IMAGE_MIME_TYPES)
        )

    def extract(self, file_bytes: bytes, filename: str) -> list[PageContent]:
        try:
            import pytesseract
            from PIL import Image, ImageEnhance, ImageFilter
        except ImportError as exc:
            raise ExtractionError(
                "pytesseract and Pillow are required for image OCR. "
                "Install with: pip install pytesseract Pillow"
            ) from exc

        # Point pytesseract at the Tesseract binary on Windows
        if os.path.exists(TESSERACT_WIN_PATH):
            pytesseract.pytesseract.tesseract_cmd = TESSERACT_WIN_PATH

        try:
            img = Image.open(io.BytesIO(file_bytes))
        except Exception as exc:
            raise ExtractionError(f"Cannot open image '{filename}': {exc}") from exc

        logger.info(
            "image_extractor.start",
            filename=filename,
            size=img.size,
            mode=img.mode,
        )

        # Pre-process image for better OCR accuracy
        img = self._preprocess(img)

        try:
            text = pytesseract.image_to_string(img, lang="eng", config="--psm 3")
            text = text.strip()
        except Exception as exc:
            raise ExtractionError(f"OCR failed for '{filename}': {exc}") from exc

        logger.info(
            "image_extractor.complete",
            filename=filename,
            chars=len(text),
        )

        return [PageContent(
            page_number=1,
            text=text,
            metadata={
                "source": "ocr_image",
                "original_size": img.size,
                "ocr_lang": "eng",
            },
        )]

    def _preprocess(self, img):
        """Apply preprocessing to improve OCR quality."""
        from PIL import Image, ImageEnhance, ImageFilter

        # Convert to RGB if needed (handles RGBA, P mode, etc.)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")

        # Scale up small images (OCR works better on larger images)
        w, h = img.size
        if w < 1000 or h < 1000:
            scale = max(1000 / w, 1000 / h)
            img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

        # Convert to grayscale
        img = img.convert("L")

        # Enhance contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(2.0)

        # Sharpen
        img = img.filter(ImageFilter.SHARPEN)

        return img
