"""
Security utility unit tests.
"""

import pytest
from app.core.security import (
    sanitize_filename,
    validate_file_extension,
    validate_file_size,
    get_file_extension,
)


def test_sanitize_removes_path_traversal():
    assert "/" not in sanitize_filename("../../etc/passwd.pdf")
    assert "\\" not in sanitize_filename("..\\windows\\system32.txt")


def test_sanitize_removes_special_chars():
    result = sanitize_filename("my file (1); rm -rf.pdf")
    assert ";" not in result
    assert " " not in result


def test_sanitize_keeps_extension():
    result = sanitize_filename("my_document.pdf")
    assert result.endswith(".pdf")


def test_sanitize_handles_unicode():
    result = sanitize_filename("résumé_médical.pdf")
    assert result.endswith(".pdf")
    assert isinstance(result, str)


def test_validate_extension_allowed():
    assert validate_file_extension("report.pdf") is True
    assert validate_file_extension("note.docx") is True
    assert validate_file_extension("data.txt") is True
    # Phase 3: images are now allowed
    assert validate_file_extension("scan.png") is True
    assert validate_file_extension("photo.jpg") is True
    assert validate_file_extension("xray.tiff") is True


def test_validate_extension_blocked():
    assert validate_file_extension("malware.exe") is False
    assert validate_file_extension("script.py") is False
    assert validate_file_extension("archive.zip") is False
    assert validate_file_extension("virus.bat") is False


def test_validate_file_size():
    max_bytes = 50 * 1024 * 1024
    assert validate_file_size(1024, max_bytes) is True
    assert validate_file_size(max_bytes, max_bytes) is True
    assert validate_file_size(max_bytes + 1, max_bytes) is False
    assert validate_file_size(0, max_bytes) is False


def test_get_file_extension():
    assert get_file_extension("document.PDF") == ".pdf"
    assert get_file_extension("file.DOCX") == ".docx"
