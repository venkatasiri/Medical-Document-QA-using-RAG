"""
PDF text extractor using PyMuPDF (fitz).

Strategy:
1. Extract selectable text from each page first.
2. If a page has little/no text (likely scanned), run OCR on the rendered page image.
3. Returns one PageContent per PDF page.
"""

import io
from typing import Optional

from app.core.logging import get_logger
from app.pipeline.extraction.base import DocumentParser, ExtractionError, PageContent

logger = get_logger(__name__)

# Minimum character count to consider a page as having real text
# (avoids OCR on pages that have a little stray text + mostly images)
MIN_TEXT_CHARS_FOR_SKIP_OCR = 50


class PdfExtractor(DocumentParser):
    """Extracts text from PDF files. Falls back to OCR for scanned pages."""

    def can_handle(self, file_type: str, mime_type: str) -> bool:
        return file_type.lower() == "pdf" or mime_type == "application/pdf"

    def extract(self, file_bytes: bytes, filename: str) -> list[PageContent]:
        try:
            import fitz  # PyMuPDF
        except ImportError as exc:
            raise ExtractionError("PyMuPDF (fitz) is not installed.") from exc

        pages: list[PageContent] = []

        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception as exc:
            raise ExtractionError(f"Cannot open PDF '{filename}': {exc}") from exc

        logger.info("pdf_extractor.start", filename=filename, page_count=len(doc))

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text").strip()
            used_ocr = False

            # Fall back to OCR if page has insufficient selectable text
            if len(text) < MIN_TEXT_CHARS_FOR_SKIP_OCR:
                ocr_text = self._ocr_page(page, page_num + 1, filename)
                if ocr_text:
                    text = ocr_text
                    used_ocr = True

            pages.append(PageContent(
                page_number=page_num + 1,
                text=text,
                metadata={
                    "used_ocr": used_ocr,
                    "width": page.rect.width,
                    "height": page.rect.height,
                },
            ))
            logger.info(
                "pdf_extractor.page_extracted",
                filename=filename,
                page=page_num + 1,
                chars=len(text),
                used_ocr=used_ocr,
            )

        doc.close()
        return pages
    
    def _ocr_page(self, page, page_num: int, filename: str) -> str:
        """Extract text using page OCR and embedded-image OCR."""
        try:
            import os
            import pytesseract
            from PIL import Image
            import fitz

            tesseract_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

            if os.path.exists(tesseract_path):
                pytesseract.pytesseract.tesseract_cmd = tesseract_path

            # First attempt: OCR the rendered PDF page
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            page_text = pytesseract.image_to_string(
                img, lang="eng"
            ).strip()

            if page_text:
                return page_text

            # Second attempt: OCR embedded PDF images
            image_texts = []

            for image_info in page.get_images(full=True):
                try:
                    xref = image_info[0]
                    image_data = page.parent.extract_image(xref)
                    image = Image.open(
                        io.BytesIO(image_data["image"])
                    )
                    image.load()

                    extracted_text = pytesseract.image_to_string(
                        image, lang="eng"
                    ).strip()

                    if extracted_text:
                        image_texts.append(extracted_text)

                except Exception as image_error:
                    logger.warning(
                        "pdf_extractor.embedded_image_ocr_failed",
                        filename=filename,
                        page=page_num,
                        error=str(image_error),
                    )

            if image_texts:
                best_text = max(image_texts, key=len)

                logger.info(
                    "pdf_extractor.embedded_image_ocr_success",
                    filename=filename,
                    page=page_num,
                    chars=len(best_text),
                )

                return best_text

            return ""

        except Exception as exc:
            logger.warning(
                "pdf_extractor.ocr_failed",
                filename=filename,
                page=page_num,
                error=str(exc),
            )
            return ""
