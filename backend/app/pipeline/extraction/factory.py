"""
Parser factory — returns the right extractor for a given file type.
"""

from app.pipeline.extraction.base import DocumentParser, ExtractionError
from app.pipeline.extraction.pdf_extractor import PdfExtractor
from app.pipeline.extraction.docx_extractor import DocxExtractor
from app.pipeline.extraction.txt_extractor import TxtExtractor
from app.pipeline.extraction.image_extractor import ImageExtractor, IMAGE_FILE_TYPES

_PARSERS: list[DocumentParser] = [
    PdfExtractor(),
    DocxExtractor(),
    TxtExtractor(),
    ImageExtractor(),
]

# All file types accepted by the pipeline (used for validation)
SUPPORTED_FILE_TYPES = {"pdf", "docx", "txt"} | IMAGE_FILE_TYPES

# MIME types for image files
IMAGE_MIME_TYPES = {
    "image/png", "image/jpeg", "image/tiff", "image/bmp",
    "image/webp", "image/gif",
}


def get_parser(file_type: str, mime_type: str) -> DocumentParser:
    """
    Return the first parser that can handle the given file type.
    Raises ExtractionError if none can.
    """
    for parser in _PARSERS:
        if parser.can_handle(file_type, mime_type):
            return parser
    raise ExtractionError(
        f"No parser available for file_type='{file_type}' mime_type='{mime_type}'"
    )


def is_supported(file_type: str) -> bool:
    """Return True if the file type is supported by any parser."""
    return file_type.lower() in SUPPORTED_FILE_TYPES
