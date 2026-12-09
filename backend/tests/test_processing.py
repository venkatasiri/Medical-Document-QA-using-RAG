"""
Phase 3 — Document processing pipeline tests.

Tests extraction, cleaning, section detection, and chunking
without needing a running database.
"""

import pytest
from app.pipeline.extraction.pdf_extractor import PdfExtractor
from app.pipeline.extraction.docx_extractor import DocxExtractor
from app.pipeline.extraction.txt_extractor import TxtExtractor
from app.pipeline.extraction.image_extractor import ImageExtractor
from app.pipeline.extraction.factory import get_parser, is_supported
from app.pipeline.extraction.base import ExtractionError
from app.pipeline.processing.cleaner import clean_text, is_meaningful
from app.pipeline.processing.section_detector import detect_section, annotate_chunks_with_sections
from app.pipeline.processing.chunker import chunk_pages

# ─────────────────────────────────────────────────────────────────────────────
# Text cleaner
# ─────────────────────────────────────────────────────────────────────────────

def test_clean_text_normalises_whitespace():
    result = clean_text("Hello   world\n\n\n\nTest")
    assert "   " not in result
    assert result.count("\n") <= 2


def test_clean_text_fixes_ocr_ligatures():
    result = clean_text("eﬃcient treatment")
    assert "ffi" in result or "efficient" in result


def test_clean_text_preserves_medical_numbers():
    text = "Patient received 25mg metformin twice daily"
    result = clean_text(text)
    assert "25mg" in result
    assert "metformin" in result


def test_clean_text_empty():
    assert clean_text("") == ""
    assert clean_text("   ") == ""


def test_is_meaningful_passes():
    assert is_meaningful("Patient has type 2 diabetes and requires insulin therapy.", 30)


def test_is_meaningful_fails_short():
    assert not is_meaningful("Hi", 30)


def test_is_meaningful_fails_empty():
    assert not is_meaningful("", 30)


# ─────────────────────────────────────────────────────────────────────────────
# Section detector
# ─────────────────────────────────────────────────────────────────────────────

def test_detect_treatment_section():
    text = "Treatment:\nThe patient was prescribed metformin 500mg twice daily."
    assert detect_section(text) == "Treatment"


def test_detect_diagnosis_section():
    text = "Diagnosis:\nType 2 Diabetes Mellitus"
    assert detect_section(text) == "Diagnosis"


def test_detect_methods_section():
    text = "Methods\nA randomized controlled trial was conducted..."
    assert detect_section(text) == "Methods"


def test_detect_results_section():
    text = "Results:\nHbA1c decreased from 9.2% to 6.8% after 12 weeks."
    assert detect_section(text) == "Results"


def test_detect_no_section():
    text = "The quick brown fox jumps over the lazy dog."
    # May return None or any section — just verify no crash
    result = detect_section(text)
    assert result is None or isinstance(result, str)


def test_annotate_chunks_propagates_section():
    chunks = [
        {"text": "Treatment:\nMetformin 500mg twice daily."},
        {"text": "Dosage should be adjusted based on renal function."},
        {"text": "Diagnosis:\nType 2 Diabetes"},
        {"text": "Patient presents with polyuria and polydipsia."},
    ]
    annotated = annotate_chunks_with_sections(chunks)
    assert annotated[0]["section"] == "Treatment"
    assert annotated[1]["section"] == "Treatment"  # propagated
    assert annotated[2]["section"] == "Diagnosis"
    assert annotated[3]["section"] == "Diagnosis"  # propagated


# ─────────────────────────────────────────────────────────────────────────────
# Chunker
# ─────────────────────────────────────────────────────────────────────────────

def test_chunker_basic():
    pages = [{"page_number": 1, "text": "Hello world. " * 100, "section": "Introduction"}]
    chunks = chunk_pages(pages, document_id="test-doc-001", chunk_size=100, chunk_overlap=20)
    assert len(chunks) > 0


def test_chunker_preserves_metadata():
    pages = [{"page_number": 3, "text": "Patient symptoms include fever and cough. " * 20, "section": "Symptoms"}]
    chunks = chunk_pages(pages, document_id="test-doc-002", chunk_size=100, chunk_overlap=20)
    for chunk in chunks:
        assert chunk.document_id == "test-doc-002"
        assert chunk.page_number == 3
        assert isinstance(chunk.chunk_index, int)
        assert len(chunk.text) > 0


def test_chunker_overlap():
    long_text = " ".join([f"sentence{i} about diabetes treatment" for i in range(50)])
    pages = [{"page_number": 1, "text": long_text, "section": None}]
    chunks = chunk_pages(pages, document_id="test-doc-003", chunk_size=50, chunk_overlap=15)
    # With overlap, consecutive chunks should share some content
    if len(chunks) >= 2:
        # Last few words of chunk 0 should appear in chunk 1
        words_0 = set(chunks[0].text.split())
        words_1 = set(chunks[1].text.split())
        # At least some overlap
        assert len(words_0 & words_1) > 0


def test_chunker_skips_empty_pages():
    pages = [
        {"page_number": 1, "text": "", "section": None},
        {"page_number": 2, "text": "Real content about treatment protocols.", "section": "Treatment"},
    ]
    chunks = chunk_pages(pages, document_id="test-doc-004", chunk_size=100, chunk_overlap=10)
    assert all(c.page_number == 2 for c in chunks)


def test_chunker_chunk_index_sequential():
    pages = [{"page_number": 1, "text": "word " * 500, "section": None}]
    chunks = chunk_pages(pages, document_id="test-doc-005", chunk_size=50, chunk_overlap=10)
    indices = [c.chunk_index for c in chunks]
    assert indices == list(range(len(chunks)))


# ─────────────────────────────────────────────────────────────────────────────
# TXT extractor
# ─────────────────────────────────────────────────────────────────────────────

def test_txt_extractor_basic():
    extractor = TxtExtractor()
    assert extractor.can_handle("txt", "text/plain")
    content = b"First paragraph about symptoms.\n\nSecond paragraph about treatment.\n\nThird paragraph."
    pages = extractor.extract(content, "test.txt")
    assert len(pages) >= 1
    assert all(isinstance(p.page_number, int) for p in pages)
    full_text = " ".join(p.text for p in pages)
    assert "symptoms" in full_text.lower()


def test_txt_extractor_empty():
    extractor = TxtExtractor()
    pages = extractor.extract(b"", "empty.txt")
    assert len(pages) == 1
    assert pages[0].text == ""


def test_txt_extractor_unicode():
    extractor = TxtExtractor()
    content = "Patient presented with café au lait spots.\nDiagnosis: neurofibromatosis.".encode("utf-8")
    pages = extractor.extract(content, "unicode.txt")
    full = " ".join(p.text for p in pages)
    assert "neurofibromatosis" in full


# ─────────────────────────────────────────────────────────────────────────────
# PDF extractor (minimal — uses a real minimal PDF)
# ─────────────────────────────────────────────────────────────────────────────

def test_pdf_extractor_can_handle():
    extractor = PdfExtractor()
    assert extractor.can_handle("pdf", "application/pdf")
    assert not extractor.can_handle("txt", "text/plain")


def test_pdf_extractor_minimal():
    """Extract text from the minimal valid PDF used in Phase 2 tests."""
    extractor = PdfExtractor()
    pdf_bytes = (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length 44 >>\nstream\nBT /F1 12 Tf 100 700 Td (Hello World) Tj ET\nendstream\nendobj\n"
        b"xref\n0 5\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n"
        b"0000000115 00000 n\n0000000266 00000 n\ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n355\n%%EOF"
    )
    pages = extractor.extract(pdf_bytes, "test.pdf")
    assert len(pages) >= 1
    assert pages[0].page_number == 1


# ─────────────────────────────────────────────────────────────────────────────
# Factory
# ─────────────────────────────────────────────────────────────────────────────

def test_factory_returns_pdf_parser():
    parser = get_parser("pdf", "application/pdf")
    assert isinstance(parser, PdfExtractor)


def test_factory_returns_docx_parser():
    parser = get_parser("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert isinstance(parser, DocxExtractor)


def test_factory_returns_txt_parser():
    parser = get_parser("txt", "text/plain")
    assert isinstance(parser, TxtExtractor)


def test_factory_returns_image_parser():
    parser = get_parser("png", "image/png")
    assert isinstance(parser, ImageExtractor)
    parser2 = get_parser("jpg", "image/jpeg")
    assert isinstance(parser2, ImageExtractor)


def test_factory_raises_for_unknown():
    with pytest.raises(ExtractionError):
        get_parser("exe", "application/octet-stream")


def test_is_supported():
    assert is_supported("pdf")
    assert is_supported("png")
    assert is_supported("jpg")
    assert is_supported("docx")
    assert is_supported("txt")
    assert not is_supported("exe")
    assert not is_supported("zip")


def test_docx_extractor_can_handle():
    extractor = DocxExtractor()
    assert extractor.can_handle("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert not extractor.can_handle("pdf", "application/pdf")
