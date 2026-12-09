"""
Medical document section detector.

Detects common medical document sections from heading patterns.
Works on both structured documents (with explicit headers) and
unstructured text (heuristic keyword matching).
"""

import re
from typing import Optional

# Ordered list of section patterns (first match wins for each line)
# Each entry: (compiled_regex, canonical_section_name)
_SECTION_PATTERNS: list[tuple[re.Pattern, str]] = []

_SECTION_DEFS: list[tuple[str, list[str]]] = [
    ("Abstract",          ["abstract"]),
    ("Introduction",      ["introduction", "background", "overview", "purpose"]),
    ("Methods",           ["methods?", "methodology", "materials? and methods?", "study design", "participants?"]),
    ("Symptoms",          ["symptoms?", "clinical presentation", "presenting complaint", "chief complaint"]),
    ("Diagnosis",         ["diagnosis", "diagnos[ei]s", "diagnostic criteria", "assessment", "impression"]),
    ("Treatment",         ["treatment", "therapy", "therapeutic", "management", "intervention"]),
    ("Medications",       ["medications?", "drugs?", "pharmacolog", "prescriptions?", "dosage", "formulary"]),
    ("Results",           ["results?", "findings?", "outcomes?"]),
    ("Discussion",        ["discussion", "interpretation"]),
    ("Conclusion",        ["conclusions?", "summary", "closing remarks"]),
    ("Recommendations",   ["recommendations?", "guidelines?", "suggestions?"]),
    ("References",        ["references", "bibliography", "citations?"]),
    ("Appendix",          ["appendix", "appendices", "supplementar"]),
    ("Plan",              ["plan", "care plan", "follow.?up", "next steps"]),
    ("History",           ["history", "past medical history", "pmh", "social history", "family history"]),
    ("Vitals",            ["vitals?", "vital signs?", "observations?"]),
    ("Lab Results",       ["lab(?:oratory)? results?", "laboratory", "lab values", "test results?"]),
    ("Imaging",           ["imaging", "radiology", "x.?ray", "mri", "ct scan", "ultrasound"]),
    ("Allergies",         ["allergies", "allergy"]),
]

for section_name, patterns in _SECTION_DEFS:
    pattern_str = r"(?:^|\n)\s*(?:" + "|".join(patterns) + r")\s*[:\-\.]?\s*(?:\n|$)"
    _SECTION_PATTERNS.append((
        re.compile(pattern_str, re.IGNORECASE | re.MULTILINE),
        section_name,
    ))


def detect_section(text: str) -> Optional[str]:
    """
    Detect the primary medical section of a text block.

    Returns the section name (e.g. "Treatment", "Diagnosis") or None.
    Checks the first 200 characters of the block where headings appear.
    """
    # Look primarily in the first part of the text (likely the heading)
    header_region = text[:200]

    for pattern, section_name in _SECTION_PATTERNS:
        if pattern.search(header_region):
            return section_name

    # Fallback: scan the full text for section markers
    for pattern, section_name in _SECTION_PATTERNS:
        if pattern.search(text[:500]):
            return section_name

    return None


def annotate_chunks_with_sections(
    chunks: list[dict],
) -> list[dict]:
    """
    Assign section labels to a list of chunk dicts in-place.

    Each chunk dict must have a "text" key.
    Propagates the last detected section to chunks that don't match any heading,
    so all chunks have a section context.
    """
    current_section: Optional[str] = None

    for chunk in chunks:
        detected = detect_section(chunk.get("text", ""))
        if detected:
            current_section = detected
        chunk["section"] = current_section

    return chunks
