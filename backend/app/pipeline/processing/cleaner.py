"""
Text cleaner.

Cleans extracted text while preserving medically meaningful content:
- Normalises whitespace
- Fixes common OCR artifacts
- Removes control characters
- Preserves numbers, units, medication names, measurements
"""

import re
import unicodedata


def clean_text(text: str) -> str:
    """
    Clean and normalise extracted text.

    Returns the cleaned string. Never discards numbers or medical abbreviations.
    """
    if not text:
        return ""

    # Normalise unicode (NFC is safest — preserves accented characters)
    text = unicodedata.normalize("NFC", text)

    # Remove null bytes and other binary control characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)

    # Fix common OCR ligature errors
    text = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
    text = text.replace("ﬃ", "ffi").replace("ﬄ", "ffl")

    # Normalise dashes/hyphens (keep hyphens in compound medical terms)
    text = re.sub(r"[–—]", "-", text)  # em/en dash → hyphen

    # Normalise quotes
    text = re.sub(r"[''`]", "'", text)
    text = re.sub(r'["""]', '"', text)

    # Remove repeated punctuation (e.g. "....." → "...")
    text = re.sub(r"\.{4,}", "...", text)
    text = re.sub(r"-{3,}", "--", text)
    text = re.sub(r"_{3,}", "__", text)

    # Collapse multiple spaces (but NOT newlines — preserve paragraph structure)
    text = re.sub(r"[ \t]+", " ", text)

    # Collapse more than 2 consecutive newlines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Remove leading/trailing whitespace from each line
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(lines)

    return text.strip()


def is_meaningful(text: str, min_chars: int = 30) -> bool:
    """
    Return True if the text contains enough content to be worth chunking.
    Filters out pages that are purely blank, headers, or OCR garbage.
    """
    if not text:
        return False
    stripped = re.sub(r"\s+", "", text)
    return len(stripped) >= min_chars
