"""
Pydantic schemas for document endpoints.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class DocumentResponse(BaseModel):
    id: str
    original_name: str
    filename: str
    file_type: str
    mime_type: str
    file_size: int
    status: str
    error_message: Optional[str] = None
    page_count: Optional[int] = None
    chunk_count: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int


class DocumentUploadResponse(BaseModel):
    document_id: str
    original_name: str
    filename: str
    file_type: str
    file_size: int
    status: str
    message: str


class DocumentDeleteResponse(BaseModel):
    document_id: str
    message: str


class ReindexResponse(BaseModel):
    document_id: str
    message: str
    note: str


class ProcessResponse(BaseModel):
    document_id: str
    status: str
    message: str


class VectorIndexResponse(BaseModel):
    document_id: str
    chunks_indexed: int
    chunks_found: int
    already_existed: bool
    status: str
    message: str
