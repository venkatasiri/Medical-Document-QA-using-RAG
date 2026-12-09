"""
DOCX text extractor using python-docx.

Preserves paragraph order and heading structure.
Returns one PageContent per logical "page" (approximated by paragraph groups
since DOCX does not have strict page boundaries).
"""

from app.core.logging import get_logger
from app.pipeline.extraction.base import DocumentParser, ExtractionError, PageContent

logger = get_logger(__name__)

# Approximate characters per "virtual page" for DOCX
# (DOCX has no real pages — we group paragraphs into virtual pages)
CHARS_PER_VIRTUAL_PAGE = 2000


class DocxExtractor(DocumentParser):
    """Extracts text from DOCX files, preserving heading structure."""

    def can_handle(self, file_type: str, mime_type: str) -> bool:
        return (
            file_type.lower() == "docx"
            or "wordprocessingml" in mime_type
        )

    def extract(self, file_bytes: bytes, filename: str) -> list[PageContent]:
        try:
            import docx
        except ImportError as exc:
            raise ExtractionError("python-docx is not installed.") from exc

        import io

        try:
            document = docx.Document(io.BytesIO(file_bytes))
        except Exception as exc:
            raise ExtractionError(f"Cannot open DOCX '{filename}': {exc}") from exc

        logger.info("docx_extractor.start", filename=filename)

        # Extract all paragraphs with their text
        all_text_parts: list[str] = []
        for para in document.paragraphs:
            text = para.text.strip()
            if text:
                all_text_parts.append(text)

        # Also extract text from tables
        for table in document.tables:
            for row in table.rows:
                row_texts = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_texts:
                    all_text_parts.append(" | ".join(row_texts))

        if not all_text_parts:
            logger.warning("docx_extractor.no_text", filename=filename)
            return [PageContent(page_number=1, text="", metadata={"source": "docx"})]

        # Group into virtual pages
        pages: list[PageContent] = []
        current_chars = 0
        current_parts: list[str] = []
        page_num = 1

        for part in all_text_parts:
            current_parts.append(part)
            current_chars += len(part)

            if current_chars >= CHARS_PER_VIRTUAL_PAGE:
                pages.append(PageContent(
                    page_number=page_num,
                    text="\n".join(current_parts),
                    metadata={"source": "docx", "virtual_page": True},
                ))
                page_num += 1
                current_parts = []
                current_chars = 0

        # Flush remaining
        if current_parts:
            pages.append(PageContent(
                page_number=page_num,
                text="\n".join(current_parts),
                metadata={"source": "docx", "virtual_page": True},
            ))

        logger.info(
            "docx_extractor.complete",
            filename=filename,
            virtual_pages=len(pages),
            total_chars=sum(len(p.text) for p in pages),
        )
        return pages
