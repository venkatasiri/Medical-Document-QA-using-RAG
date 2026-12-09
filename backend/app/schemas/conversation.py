"""
Pydantic schemas for conversation endpoints.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.schemas.chat import CitationSchema


class MessageSchema(BaseModel):
    id: str
    role: str
    content: str
    citations: List[CitationSchema] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationSummary(BaseModel):
    id: str
    title: Optional[str] = None
    document_ids: Optional[list] = None
    message_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(BaseModel):
    id: str
    title: Optional[str] = None
    document_ids: Optional[list] = None
    messages: List[MessageSchema] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
