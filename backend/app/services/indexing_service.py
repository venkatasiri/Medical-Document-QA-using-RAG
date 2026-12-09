"""
Document Indexing Service — Phase 4.

Loads DocumentChunk rows from PostgreSQL, generates embeddings via the
configured EmbeddingProvider (Sentence Transformers), and upserts the
vectors into the configured VectorStore (ChromaDB).

Designed to be called from a FastAPI background task or directly from
an endpoint handler.  Creates its own DB session so it is safe to run
outside of a request context.

Medical safety notes:
- Chunk text is NOT logged.
- Document metadata (filename, IDs, indices) is logged at INFO level only.
"""

from dataclasses import dataclass

from sqlalchemy import select

from app.core.logging import get_logger
from app.db.models.chunk import DocumentChunk
from app.db.models.document import Document
from app.db.session import AsyncSessionLocal

logger = get_logger(__name__)


@dataclass
class IndexingResult:
    document_id: str
    chunks_found: int
    chunks_indexed: int
    already_existed: bool


async def index_document(document_id: str) -> IndexingResult:
    """
    Load chunks from PostgreSQL, embed with SentenceTransformers, upsert to ChromaDB.
    Creates its own DB session (safe for background task use).
    Does NOT change document.status -- leaves it as READY.
    Does NOT log chunk text (medical data).
    """
    from app.services.embedding.factory import get_embedding_provider
    from app.services.vector_store.factory import get_vector_store

    async with AsyncSessionLocal() as db:
        # Load document
        result = await db.execute(select(Document).where(Document.id == document_id))
        doc = result.scalar_one_or_none()
        if doc is None:
            raise ValueError(f"Document {document_id} not found")

        # Load chunks
        chunks_result = await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        )
        chunks = chunks_result.scalars().all()

        if not chunks:
            raise ValueError(f"No chunks found for document {document_id}")

        logger.info("indexing.started", document_id=document_id, chunk_count=len(chunks))

        embedding_provider = get_embedding_provider()
        vector_store = get_vector_store()

        # Delete existing vectors (idempotent)
        deleted_count = await vector_store.delete_document(document_id)
        already_existed = deleted_count > 0

        # Embed all chunks in a single batched call
        logger.info(
            "indexing.batch_embed_started",
            document_id=document_id,
            chunk_count=len(chunks),
        )
        texts = [c.text for c in chunks]
        embeddings = embedding_provider.embed_documents(texts)
        chunk_dicts = [
            {
                "id": chunk.id,
                "document_id": document_id,
                "text": chunk.text,
                "embedding": embedding,
                "metadata": {
                    "document_id": document_id,
                    "chunk_id": chunk.id,
                    "chunk_index": chunk.chunk_index,
                    "filename": doc.original_name,
                    "page_number": chunk.page_number or 0,
                    "section": chunk.section or "",
                },
            }
            for chunk, embedding in zip(chunks, embeddings)
        ]

        logger.info("indexing.embedding_done", document_id=document_id, chunk_count=len(chunk_dicts))

        indexed_count = await vector_store.add_chunks(chunk_dicts)

        logger.info("indexing.indexed", document_id=document_id, indexed_count=indexed_count)

        return IndexingResult(
            document_id=document_id,
            chunks_found=len(chunks),
            chunks_indexed=indexed_count,
            already_existed=already_existed,
        )
