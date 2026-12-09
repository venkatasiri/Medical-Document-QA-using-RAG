"""
Document management API endpoints — Phase 3 (with processing pipeline).
"""

import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import get_db
from app.core.logging import get_logger
from app.core.security import (
    ALLOWED_EXTENSIONS,
    ALLOWED_EXTENSIONS_DISPLAY,
    get_file_extension,
    is_image_file,
    sanitize_filename,
    validate_file_extension,
    validate_file_size,
)
from app.schemas.common import APIResponse
from app.schemas.document import (
    DocumentDeleteResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
    ProcessResponse,
    ReindexResponse,
    VectorIndexResponse,
)
from app.services.document_service import DocumentNotFoundError, DocumentService
from app.services.storage import StorageError, get_storage_service, make_storage_filename

router = APIRouter(prefix="/documents", tags=["documents"])
logger = get_logger(__name__)

# MIME types that are always accepted regardless of content_type header
_ALWAYS_ACCEPT_MIMES = {"application/octet-stream", ""}

# Map extension → canonical MIME type
_MIME_MAP = {
    ".pdf":  "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt":  "text/plain",
    ".png":  "image/png",
    ".jpg":  "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
    ".tif":  "image/tiff",
    ".bmp":  "image/bmp",
    ".webp": "image/webp",
}

_ALLOWED_CONTENT_TYPES = set(_MIME_MAP.values()) | _ALWAYS_ACCEPT_MIMES


def _doc_not_found(document_id: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={
            "success": False,
            "data": None,
            "error": {
                "code": "DOCUMENT_NOT_FOUND",
                "message": f"Document '{document_id}' not found.",
            },
        },
    )


# ── Upload ────────────────────────────────────────────────────────────────────

@router.post(
    "/upload",
    response_model=APIResponse[DocumentUploadResponse],
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a medical document (PDF, DOCX, TXT) or an image (PNG, JPG, etc.).

    Images are processed via OCR. After upload the document is queued for
    background processing: extraction → cleaning → chunking.
    """
    from app.services.processing_service import process_document

    settings = get_settings()

    logger.info(
        "document_upload_started",
        filename=file.filename,
        content_type=file.content_type,
    )

    # ── Validate filename ────────────────────────────────────────
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "success": False, "data": None,
                "error": {"code": "MISSING_FILENAME", "message": "No filename provided."},
            },
        )

    if not validate_file_extension(file.filename):
        ext = get_file_extension(file.filename)
        logger.warning("invalid_file_type", filename=file.filename, extension=ext)
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "success": False, "data": None,
                "error": {
                    "code": "UNSUPPORTED_FILE_TYPE",
                    "message": f"File type '{ext}' is not supported. Allowed: {ALLOWED_EXTENSIONS_DISPLAY}",
                },
            },
        )

    # ── Validate MIME type (lenient — browsers are inconsistent with images) ─
    content_type = (file.content_type or "").lower().split(";")[0].strip()
    if content_type and content_type not in _ALLOWED_CONTENT_TYPES:
        logger.warning("invalid_mime_type", filename=file.filename, content_type=content_type)
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "success": False, "data": None,
                "error": {
                    "code": "UNSUPPORTED_MEDIA_TYPE",
                    "message": f"Content type '{content_type}' is not allowed.",
                },
            },
        )

    # ── Read file ────────────────────────────────────────────────
    contents = await file.read()

    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "success": False, "data": None,
                "error": {"code": "EMPTY_FILE", "message": "Uploaded file is empty."},
            },
        )

    if not validate_file_size(len(contents), settings.max_upload_size_bytes):
        logger.warning("file_size_exceeded", filename=file.filename, size=len(contents))
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "success": False, "data": None,
                "error": {
                    "code": "FILE_TOO_LARGE",
                    "message": f"File exceeds the {settings.max_upload_size_mb} MB limit.",
                },
            },
        )

    # ── Prepare safe names ───────────────────────────────────────
    extension = get_file_extension(file.filename)
    file_type = extension.lstrip(".")
    original_name = sanitize_filename(file.filename)
    document_id = str(uuid.uuid4())
    storage_filename = make_storage_filename(document_id, extension)
    resolved_mime = _MIME_MAP.get(extension, content_type or "application/octet-stream")

    # ── Store file ───────────────────────────────────────────────
    storage = get_storage_service()
    file_stored = False
    try:
        file_path = await storage.save(contents, storage_filename)
        file_stored = True
    except StorageError as exc:
        logger.error("document_upload_failed", filename=original_name, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False, "data": None,
                "error": {"code": "STORAGE_ERROR", "message": "Failed to store uploaded file."},
            },
        )

    # ── Create DB record ─────────────────────────────────────────
    svc = DocumentService(db)
    try:
        doc = await svc.create(
            original_name=original_name,
            filename=storage_filename,
            file_path=file_path,
            file_type=file_type,
            mime_type=resolved_mime,
            file_size=len(contents),
        )
    except Exception as exc:
        if file_stored:
            await storage.delete(storage_filename)
        logger.error("document_upload_failed", filename=original_name, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False, "data": None,
                "error": {"code": "DATABASE_ERROR", "message": "Failed to create document record."},
            },
        )

    # ── Schedule background processing ──────────────────────────
    background_tasks.add_task(process_document, doc.id)

    logger.info(
        "document_upload_success",
        document_id=doc.id,
        original_name=original_name,
        file_type=file_type,
        file_size=len(contents),
        is_image=is_image_file(file.filename),
    )

    return APIResponse.ok(
        DocumentUploadResponse(
            document_id=doc.id,
            original_name=doc.original_name,
            filename=doc.filename,
            file_type=doc.file_type,
            file_size=doc.file_size,
            status=doc.status,
            message=(
                "Image uploaded. OCR processing queued."
                if is_image_file(file.filename)
                else "Document uploaded. Processing queued."
            ),
        )
    )


# ── List ──────────────────────────────────────────────────────────────────────

@router.get("", response_model=APIResponse[DocumentListResponse])
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    svc = DocumentService(db)
    docs, total = await svc.list(
        page=page, page_size=page_size,
        status_filter=status_filter, search=search,
    )
    return APIResponse.ok(DocumentListResponse(
        items=[DocumentResponse.model_validate(d) for d in docs],
        total=total, page=page, page_size=page_size,
    ))


# ── Get one ───────────────────────────────────────────────────────────────────

@router.get("/{document_id}", response_model=APIResponse[DocumentResponse])
async def get_document(document_id: str, db: AsyncSession = Depends(get_db)):
    svc = DocumentService(db)
    try:
        doc = await svc.get_by_id(document_id)
    except DocumentNotFoundError:
        raise _doc_not_found(document_id)
    return APIResponse.ok(DocumentResponse.model_validate(doc))


# ── Download ──────────────────────────────────────────────────────────────────

@router.get("/{document_id}/file")
async def download_document(document_id: str, db: AsyncSession = Depends(get_db)):
    """Serve the original uploaded file securely."""
    svc = DocumentService(db)
    try:
        doc = await svc.get_by_id(document_id)
    except DocumentNotFoundError:
        raise _doc_not_found(document_id)

    storage = get_storage_service()
    abs_path = storage.get_absolute_path(doc.file_path)

    if not abs_path or not await storage.exists(doc.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "success": False, "data": None,
                "error": {"code": "FILE_NOT_FOUND", "message": "Stored file not found."},
            },
        )

    return FileResponse(
        path=abs_path,
        media_type=doc.mime_type or "application/octet-stream",
        filename=doc.original_name,
    )


# ── Delete ────────────────────────────────────────────────────────────────────

@router.delete("/{document_id}", response_model=APIResponse[DocumentDeleteResponse])
async def delete_document(document_id: str, db: AsyncSession = Depends(get_db)):
    svc = DocumentService(db)
    try:
        await svc.delete(document_id)
    except DocumentNotFoundError:
        raise _doc_not_found(document_id)
    except Exception as exc:
        logger.error("document_delete_failed", document_id=document_id, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False, "data": None,
                "error": {"code": "DELETE_FAILED", "message": "Failed to delete document."},
            }
        )
    return APIResponse.ok(DocumentDeleteResponse(
        document_id=document_id, message="Document deleted successfully.",
    ))


# ── Re-index ──────────────────────────────────────────────────────────────────

@router.post("/{document_id}/reindex", response_model=APIResponse[ReindexResponse])
async def reindex_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Re-run the processing pipeline on an existing document."""
    from app.services.processing_service import process_document

    svc = DocumentService(db)
    try:
        doc = await svc.get_by_id(document_id)
    except DocumentNotFoundError:
        raise _doc_not_found(document_id)

    # Reset status so the frontend shows processing is happening
    await svc.update_status(document_id, "UPLOADED", error_message=None)
    background_tasks.add_task(process_document, document_id)

    logger.info("document_reindex_queued", document_id=document_id)

    return APIResponse.ok(ReindexResponse(
        document_id=document_id,
        message="Re-processing queued.",
        note=(
            "The document will transition through PROCESSING → INDEXING → READY. "
            "After status returns to READY, call POST /api/documents/{document_id}/index "
            "to update the vector store."
        ),
    ))


# ── Vector-index ──────────────────────────────────────────────────────────────

@router.post("/{document_id}/index", response_model=APIResponse[VectorIndexResponse])
async def index_document_endpoint(
    document_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Index a READY document into ChromaDB for semantic vector search."""
    from app.services.indexing_service import index_document
    from app.schemas.document import VectorIndexResponse

    svc = DocumentService(db)
    try:
        doc = await svc.get_by_id(document_id)
    except DocumentNotFoundError:
        raise _doc_not_found(document_id)

    if doc.status != "ready":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "success": False,
                "data": None,
                "error": {
                    "code": "DOCUMENT_NOT_READY",
                    "message": f"Document status is '{doc.status}'. Must be READY to index.",
                },
            },
        )

    try:
        result = await index_document(document_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "success": False,
                "data": None,
                "error": {"code": "INDEXING_FAILED", "message": str(exc)},
            },
        )
    except Exception as exc:
        logger.error("document_index_failed", document_id=document_id, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "data": None,
                "error": {"code": "INDEXING_ERROR", "message": "Vector indexing failed."},
            },
        )

    return APIResponse.ok(VectorIndexResponse(
        document_id=document_id,
        chunks_indexed=result.chunks_indexed,
        chunks_found=result.chunks_found,
        already_existed=result.already_existed,
        status="READY",
        message=f"Indexed {result.chunks_indexed} chunks into vector store.",
    ))


# ── Process ────────────────────────────────────────────────────────────────────

@router.post("/{document_id}/process", response_model=APIResponse[ProcessResponse])
async def process_document_endpoint(
    document_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Trigger (or re-trigger) the processing pipeline for a document."""
    from app.services.processing_service import process_document

    svc = DocumentService(db)
    try:
        doc = await svc.get_by_id(document_id)
    except DocumentNotFoundError:
        raise _doc_not_found(document_id)

    await svc.update_status(document_id, "UPLOADED", error_message=None)
    background_tasks.add_task(process_document, document_id)

    logger.info("document_process_queued", document_id=document_id)

    return APIResponse.ok(ProcessResponse(
        document_id=document_id,
        status="PROCESSING",
        message="Processing queued.",
    ))


# ── Chunks (debug) ────────────────────────────────────────────────────────────

@router.get("/{document_id}/chunks", response_model=APIResponse[list[dict]])
async def list_chunks(document_id: str, db: AsyncSession = Depends(get_db)):
    """List chunks for a document (development/debug endpoint)."""
    from sqlalchemy import select
    from app.db.models.chunk import DocumentChunk

    svc = DocumentService(db)
    try:
        await svc.get_by_id(document_id)
    except DocumentNotFoundError:
        raise _doc_not_found(document_id)

    result = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index)
    )
    chunks = result.scalars().all()
    return APIResponse.ok([
        {
            "id": c.id,
            "chunk_index": c.chunk_index,
            "page_number": c.page_number,
            "section": c.section,
            "text_preview": c.text[:200] + ("..." if len(c.text) > 200 else ""),
            "token_count": c.token_count,
            "char_count": c.char_count,
        }
        for c in chunks
    ])
