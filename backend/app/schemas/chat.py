"""
Pydantic schemas for chat/query endpoints.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class ChatQueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None
    document_ids: Optional[List[str]] = None  # UUIDs as strings


class CitationSchema(BaseModel):
    citation_id: int
    document_id: str
    document_name: str
    chunk_id: str
    page_number: Optional[int] = None
    section: Optional[str] = None
    source_text: str
    relevance_score: Optional[float] = None


class ChatQueryResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    citations: List[CitationSchema]
    abstained: bool = False
    retrieval_metadata: Optional[dict] = None
