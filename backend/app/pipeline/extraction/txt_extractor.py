"""
Plain-text extractor.
Splits content into virtual pages to preserve consistency with PDF/DOCX output.
"""

from app.core.logging import get_logger
from app.pipeline.extraction.base import DocumentParser, ExtractionError, PageContent

logger = get_logger(__name__)

CHARS_PER_VIRTUAL_PAGE = 3000


class TxtExtractor(DocumentParser):
    """Extracts text from plain .txt files."""

    def can_handle(self, file_type: str, mime_type: str) -> bool:
        return file_type.lower() == "txt" or "text/plain" in mime_type

    def extract(self, file_bytes: bytes, filename: str) -> list[PageContent]:
        try:
            text = file_bytes.decode("utf-8", errors="replace")
        except Exception as exc:
            raise ExtractionError(f"Cannot decode text file '{filename}': {exc}") from exc

        text = text.strip()
        if not text:
            logger.warning("txt_extractor.empty", filename=filename)
            return [PageContent(page_number=1, text="", metadata={"source": "txt"})]

        # Split into virtual pages at paragraph boundaries
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        pages: list[PageContent] = []
        current_parts: list[str] = []
        current_chars = 0
        page_num = 1

        for para in paragraphs:
            current_parts.append(para)
            current_chars += len(para)
            if current_chars >= CHARS_PER_VIRTUAL_PAGE:
                pages.append(PageContent(
                    page_number=page_num,
                    text="\n\n".join(current_parts),
                    metadata={"source": "txt"},
                ))
                page_num += 1
                current_parts = []
                current_chars = 0

        if current_parts:
            pages.append(PageContent(
                page_number=page_num,
                text="\n\n".join(current_parts),
                metadata={"source": "txt"},
            ))

        logger.info(
            "txt_extractor.complete",
            filename=filename,
            virtual_pages=len(pages),
            total_chars=sum(len(p.text) for p in pages),
        )
        return pages
