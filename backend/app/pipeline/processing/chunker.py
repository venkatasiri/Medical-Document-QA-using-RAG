"""
Text chunker — splits cleaned text into overlapping chunks.

Strategy (priority order):
1. Respect section boundaries when possible.
2. Split at paragraph boundaries.
3. Split at sentence boundaries.
4. Hard character split as last resort.

Each chunk carries full metadata: document_id, page_number, section,
chunk_index, token_count, char_count.
"""

import re
import uuid
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ChunkData:
    """A single text chunk with all metadata needed for storage."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str = ""
    chunk_index: int = 0
    page_number: Optional[int] = None
    section: Optional[str] = None
    text: str = ""
    cleaned_text: str = ""
    token_count: int = 0
    char_count: int = 0
    metadata: dict = field(default_factory=dict)


def _count_tokens_approx(text: str) -> int:
    """Approximate token count (1 token ≈ 4 characters — avoids tiktoken dependency here)."""
    return max(1, len(text) // 4)


def _split_into_sentences(text: str) -> list[str]:
    """Split text into sentences using a simple regex."""
    # Split on sentence-ending punctuation followed by whitespace
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def _split_into_paragraphs(text: str) -> list[str]:
    """Split text on blank lines."""
    return [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]


def chunk_pages(
    pages: list[dict],  # list of {page_number, text, section}
    document_id: str,
    chunk_size: int = 400,      # target tokens per chunk
    chunk_overlap: int = 80,    # overlap tokens
    min_chunk_size: int = 50,   # discard tiny fragments
) -> list[ChunkData]:
    """
    Convert a list of page dicts into overlapping ChunkData objects.

    Args:
        pages: List of dicts with keys: page_number (int), text (str), section (str|None).
        document_id: UUID string of the parent document.
        chunk_size: Target tokens per chunk.
        chunk_overlap: Overlap tokens between consecutive chunks.
        min_chunk_size: Minimum tokens to keep a chunk.

    Returns:
        List of ChunkData objects ready for DB insertion.
    """
    chunks: list[ChunkData] = []
    chunk_index = 0

    for page in pages:
        page_number = page.get("page_number", 1)
        section = page.get("section")
        text = page.get("text", "").strip()

        if not text:
            continue

        # Split page text into paragraph-level segments
        paragraphs = _split_into_paragraphs(text)
        if not paragraphs:
            paragraphs = [text]

        # Accumulate paragraphs into chunks of ~chunk_size tokens
        buffer: list[str] = []
        buffer_tokens = 0

        for para in paragraphs:
            para_tokens = _count_tokens_approx(para)

            # If a single paragraph is larger than chunk_size, split by sentences
            if para_tokens > chunk_size:
                # Flush current buffer first
                if buffer:
                    chunk_text = " ".join(buffer)
                    if _count_tokens_approx(chunk_text) >= min_chunk_size:
                        chunks.append(_make_chunk(
                            chunk_text, chunk_index, document_id,
                            page_number, section,
                        ))
                        chunk_index += 1
                    buffer = []
                    buffer_tokens = 0

                # Split the large paragraph by sentences
                sentences = _split_into_sentences(para)
                sent_buffer: list[str] = []
                sent_tokens = 0

                for sent in sentences:
                    t = _count_tokens_approx(sent)
                    if sent_tokens + t > chunk_size and sent_buffer:
                        chunk_text = " ".join(sent_buffer)
                        if _count_tokens_approx(chunk_text) >= min_chunk_size:
                            chunks.append(_make_chunk(
                                chunk_text, chunk_index, document_id,
                                page_number, section,
                            ))
                            chunk_index += 1
                        # Keep overlap: last ~chunk_overlap tokens of sentences
                        overlap_buf: list[str] = []
                        overlap_tok = 0
                        for s in reversed(sent_buffer):
                            st = _count_tokens_approx(s)
                            if overlap_tok + st <= chunk_overlap:
                                overlap_buf.insert(0, s)
                                overlap_tok += st
                            else:
                                break
                        sent_buffer = overlap_buf
                        sent_tokens = overlap_tok

                    sent_buffer.append(sent)
                    sent_tokens += t

                if sent_buffer:
                    chunk_text = " ".join(sent_buffer)
                    if _count_tokens_approx(chunk_text) >= min_chunk_size:
                        chunks.append(_make_chunk(
                            chunk_text, chunk_index, document_id,
                            page_number, section,
                        ))
                        chunk_index += 1

            else:
                if buffer_tokens + para_tokens > chunk_size and buffer:
                    # Flush current buffer
                    chunk_text = " ".join(buffer)
                    if _count_tokens_approx(chunk_text) >= min_chunk_size:
                        chunks.append(_make_chunk(
                            chunk_text, chunk_index, document_id,
                            page_number, section,
                        ))
                        chunk_index += 1

                    # Keep overlap from the end of the buffer
                    overlap_buf: list[str] = []
                    overlap_tok = 0
                    for b in reversed(buffer):
                        bt = _count_tokens_approx(b)
                        if overlap_tok + bt <= chunk_overlap:
                            overlap_buf.insert(0, b)
                            overlap_tok += bt
                        else:
                            break
                    buffer = overlap_buf
                    buffer_tokens = overlap_tok

                buffer.append(para)
                buffer_tokens += para_tokens

        # Flush remaining buffer for this page
        if buffer:
            chunk_text = " ".join(buffer)
            if _count_tokens_approx(chunk_text) >= min_chunk_size:
                chunks.append(_make_chunk(
                    chunk_text, chunk_index, document_id,
                    page_number, section,
                ))
                chunk_index += 1

    return chunks


def _make_chunk(
    text: str,
    index: int,
    document_id: str,
    page_number: Optional[int],
    section: Optional[str],
) -> ChunkData:
    """Construct a ChunkData from raw text + metadata."""
    return ChunkData(
        id=str(uuid.uuid4()),
        document_id=document_id,
        chunk_index=index,
        page_number=page_number,
        section=section,
        text=text,
        cleaned_text=text,   # caller may replace with separately cleaned version
        token_count=_count_tokens_approx(text),
        char_count=len(text),
        metadata={
            "page_number": page_number,
            "section": section,
            "chunk_index": index,
        },
    )
