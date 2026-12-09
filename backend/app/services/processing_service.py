
"""
Document processing service — Phase 3 and Phase 4.

Extracts, cleans, chunks, stores, embeds, and indexes documents.
"""

import traceback

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models.chunk import DocumentChunk
from app.db.models.document import Document, DocumentStatus
from app.db.session import AsyncSessionLocal
from app.pipeline.extraction.base import ExtractionError
from app.pipeline.extraction.factory import get_parser
from app.pipeline.processing.chunker import ChunkData, chunk_pages
from app.pipeline.processing.cleaner import clean_text, is_meaningful
from app.pipeline.processing.section_detector import annotate_chunks_with_sections
from app.services.storage import get_storage_service

logger = get_logger(__name__)


async def process_document(document_id: str) -> None:
    """Process and automatically index an uploaded document."""

    settings = get_settings()
    storage = get_storage_service()

    logger.info(
        "processing_service.background_task_started",
        document_id=document_id,
    )

    async with AsyncSessionLocal() as db:
        try:
            await _run_pipeline(db, document_id, settings, storage)

            # Save chunks to PostgreSQL before indexing.
            await db.commit()

            # Phase 4: Generate embeddings and index in ChromaDB.
            from app.services.indexing_service import index_document

            index_result = await index_document(document_id)

            logger.info(
                "processing_service.vector_indexing_complete",
                document_id=document_id,
                chunks_indexed=index_result.chunks_indexed,
            )

            logger.info(
                "processing_service.background_task_complete",
                document_id=document_id,
            )

        except Exception as exc:
            await db.rollback()

            logger.error(
                "processing_service.unhandled_error",
                document_id=document_id,
                error=str(exc),
                traceback=traceback.format_exc(),
            )

            try:
                async with AsyncSessionLocal() as err_db:
                    await _mark_failed(err_db, document_id, str(exc))
                    await err_db.commit()
            except Exception as inner:
                logger.error(
                    "processing_service.failed_to_mark_failed",
                    document_id=document_id,
                    error=str(inner),
                )


async def _run_pipeline(
    db: AsyncSession,
    document_id: str,
    settings,
    storage,
) -> None:
    """Extract, clean, chunk, and save document text."""

    # 1. Load document.
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    doc = result.scalar_one_or_none()

    if doc is None:
        logger.error(
            "processing_service.document_not_found",
            document_id=document_id,
        )
        return

    logger.info(
        "processing_service.start",
        document_id=document_id,
        filename=doc.original_name,
        file_type=doc.file_type,
    )

    # 2. Mark PROCESSING.
    doc.status = DocumentStatus.PROCESSING

    # 3. Load file.
    try:
        file_bytes = await storage.load(doc.file_path)
    except Exception as exc:
        raise ExtractionError(
            f"Cannot load file from storage: {exc}"
        ) from exc

    # 4. Select parser.
    parser = get_parser(doc.file_type, doc.mime_type)

    # 5. Extract pages.
    try:
        pages = parser.extract(file_bytes, doc.original_name)
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(f"Extraction failed: {exc}") from exc

    logger.info(
        "processing_service.extracted",
        document_id=document_id,
        pages=len(pages),
    )

    # 6. Clean text and filter empty pages.
    cleaned_pages: list[dict] = []

    for page in pages:
        cleaned = clean_text(page.text)

        if is_meaningful(cleaned, min_chars=settings.min_chunk_size):
            cleaned_pages.append({
                "page_number": page.page_number,
                "text": cleaned,
                "section": None,
                "metadata": page.metadata,
            })

    page_count = len(pages)

    logger.info(
        "processing_service.cleaned",
        document_id=document_id,
        total_pages=page_count,
        meaningful_pages=len(cleaned_pages),
    )

    if not cleaned_pages:
        raise ExtractionError(
            "No meaningful text could be extracted from this document."
        )

    # 7. Mark INDEXING.
    doc.status = DocumentStatus.INDEXING
    doc.page_count = page_count

    # 8. Create chunks.
    chunks: list[ChunkData] = chunk_pages(
        pages=cleaned_pages,
        document_id=document_id,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        min_chunk_size=settings.min_chunk_size,
    )

    logger.info(
        "processing_service.chunked",
        document_id=document_id,
        chunk_count=len(chunks),
    )

    # 9. Detect sections.
    chunk_dicts = [
        {"text": c.text, "section": c.section}
        for c in chunks
    ]

    annotated = annotate_chunks_with_sections(chunk_dicts)

    for chunk, ann in zip(chunks, annotated):
        chunk.section = ann.get("section")

    # 10. Delete old PostgreSQL chunks.
    old_chunks = await db.execute(
        select(DocumentChunk).where(
            DocumentChunk.document_id == document_id
        )
    )

    for old_chunk in old_chunks.scalars().all():
        await db.delete(old_chunk)

    # 11. Save new chunks.
    for chunk in chunks:
        db_chunk = DocumentChunk(
            id=chunk.id,
            document_id=document_id,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            section=chunk.section,
            text=chunk.text,
            cleaned_text=chunk.cleaned_text,
            token_count=chunk.token_count,
            char_count=chunk.char_count,
            chunk_metadata={
                "page_number": chunk.page_number,
                "section": chunk.section,
                "chunk_index": chunk.chunk_index,
            },
        )
        db.add(db_chunk)

    # 12. Mark READY. Vector indexing follows after PostgreSQL commit.
    doc.status = DocumentStatus.READY
    doc.page_count = page_count
    doc.chunk_count = len(chunks)
    doc.error_message = None

    logger.info(
        "processing_service.complete",
        document_id=document_id,
        status="READY",
        page_count=page_count,
        chunk_count=len(chunks),
    )


async def _mark_failed(
    db: AsyncSession,
    document_id: str,
    error_message: str,
) -> None:
    """Mark a document as FAILED after a processing error."""

    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    doc = result.scalar_one_or_none()

    if doc:
        doc.status = DocumentStatus.FAILED
        doc.error_message = error_message[:1000]
