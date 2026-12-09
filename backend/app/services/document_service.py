"""
Document service — all database operations for documents.

This layer sits between the API routers and the ORM/storage layers.
The RAG pipeline (Phase 3+) will also use this service to update
document status, page counts, and chunk counts.
"""

import uuid
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.document import Document, DocumentStatus
from app.services.storage import StorageError, get_storage_service

logger = get_logger(__name__)


class DocumentNotFoundError(Exception):
    pass


class DocumentService:
    """Handles all document CRUD operations."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.storage = get_storage_service()

    # ── Create ─────────────────────────────────────────────────

    async def create(
        self,
        *,
        original_name: str,
        filename: str,
        file_path: str,
        file_type: str,
        mime_type: str,
        file_size: int,
    ) -> Document:
        """Insert a new Document record with status UPLOADED."""
        doc = Document(
            id=str(uuid.uuid4()),
            original_name=original_name,
            filename=filename,
            file_path=file_path,
            file_type=file_type,
            mime_type=mime_type,
            file_size=file_size,
            status=DocumentStatus.UPLOADED,
            chunk_count=0,
        )
        self.db.add(doc)
        # We do NOT flush here — the get_db dependency commits on request completion.
        # Flushing inside a function-scoped async session causes greenlet teardown
        # issues with aiosqlite in tests. The caller gets the doc object with its
        # pre-assigned id immediately (no DB round-trip needed for UUID ids).
        logger.info(
            "document_service.created",
            document_id=doc.id,
            original_name=original_name,
            file_type=file_type,
            file_size=file_size,
        )
        return doc

    # ── Read ──────────────────────────────────────────────────

    async def get_by_id(self, document_id: str) -> Document:
        """Return a Document or raise DocumentNotFoundError."""
        result = await self.db.execute(
            select(Document).where(Document.id == document_id)
        )
        doc = result.scalar_one_or_none()
        if doc is None:
            raise DocumentNotFoundError(f"Document {document_id!r} not found")
        return doc

    async def list(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
    ) -> tuple[list[Document], int]:
        """Return (documents, total_count) with pagination, optional filters."""
        query = select(Document)
        count_query = select(func.count(Document.id))

        if status_filter:
            query = query.where(Document.status == status_filter)
            count_query = count_query.where(Document.status == status_filter)

        if search:
            pattern = f"%{search}%"
            query = query.where(Document.original_name.ilike(pattern))
            count_query = count_query.where(Document.original_name.ilike(pattern))

        # Newest first
        query = query.order_by(Document.created_at.desc())

        # Pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)

        result = await self.db.execute(query)
        count_result = await self.db.execute(count_query)

        docs = list(result.scalars().all())
        total = count_result.scalar_one()
        return docs, total

    # ── Update ────────────────────────────────────────────────

    async def update_status(
        self,
        document_id: str,
        status: str,
        *,
        error_message: Optional[str] = None,
        page_count: Optional[int] = None,
        chunk_count: Optional[int] = None,
    ) -> Document:
        """Update document status and optional metadata fields."""
        doc = await self.get_by_id(document_id)
        doc.status = status
        if error_message is not None:
            doc.error_message = error_message
        if page_count is not None:
            doc.page_count = page_count
        if chunk_count is not None:
            doc.chunk_count = chunk_count
        # No explicit flush — session commits at request boundary
        logger.info(
            "document_service.status_updated",
            document_id=document_id,
            status=status,
        )
        return doc

    # ── Delete ────────────────────────────────────────────────

    async def delete(self, document_id: str) -> None:
        """
        Delete a document, its chunks, citations, and ChromaDB vectors.

        Deletion order matters:
          1. Delete file from disk (non-blocking on failure)
          2. Delete citations that reference this document's chunks  ← must come
             before chunk deletion to avoid NOT NULL FK violation
          3. Delete the document record (ORM cascade removes chunks)
          4. Remove vectors from ChromaDB
        """
        from sqlalchemy import delete as sql_delete
        from app.db.models.citation import Citation
        from app.db.models.chunk import DocumentChunk

        doc = await self.get_by_id(document_id)
        file_path = doc.file_path

        # 1. Delete the stored file
        try:
            file_exists = await self.storage.exists(file_path)
            if file_exists:
                await self.storage.delete(file_path)
                logger.info(
                    "document_service.file_deleted",
                    document_id=document_id,
                    file_path=file_path,
                )
            else:
                logger.warning(
                    "document_service.file_missing_on_delete",
                    document_id=document_id,
                    file_path=file_path,
                )
        except StorageError as exc:
            logger.error(
                "document_service.file_delete_failed",
                document_id=document_id,
                error=str(exc),
            )

        # 2. Delete all citations whose chunk_id belongs to this document.
        #    Must happen BEFORE chunks are deleted to avoid NOT NULL FK violation.
        chunk_ids_result = await self.db.execute(
            select(DocumentChunk.id).where(DocumentChunk.document_id == document_id)
        )
        chunk_ids = chunk_ids_result.scalars().all()
        if chunk_ids:
            await self.db.execute(
                sql_delete(Citation).where(Citation.chunk_id.in_(chunk_ids))
            )
            logger.info(
                "document_service.citations_deleted",
                document_id=document_id,
                chunk_count=len(chunk_ids),
            )

        # 3. Delete the document record — ORM cascade removes document_chunks
        await self.db.delete(doc)
        await self.db.flush()

        # 4. Remove vectors from ChromaDB (best-effort — don't fail delete if Chroma is down)
        try:
            from app.services.vector_store.factory import get_vector_store
            vs = get_vector_store()
            await vs.delete_document(document_id)
            logger.info("document_service.vectors_deleted", document_id=document_id)
        except Exception as exc:
            logger.warning(
                "document_service.vector_delete_failed",
                document_id=document_id,
                error=str(exc)[:200],
            )

        logger.info("document_service.deleted", document_id=document_id)
