"""
Chat / question-answering API.

RAG pipeline (Phase 4):
  User Question
       ↓
  Sentence Transformer Embedding
       ↓
  ChromaDB Semantic Search  (falls back to PostgreSQL keyword search)
       ↓
  Relevant Chunks
       ↓
  Context Builder
       ↓
  local Hugging Face LLM   (via LocalHFProvider)
       ↓
  Grounded Answer  +  Source Citations
       ↓
  Persisted in PostgreSQL (conversations / messages / citations)

API keys are never returned in responses or written to logs.
"""

import uuid
from typing import Optional
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import get_db
from app.core.logging import get_logger
from app.db.models.chunk import DocumentChunk
from app.db.models.citation import Citation
from app.db.models.conversation import Conversation, Message
from app.db.models.document import Document
from app.schemas.chat import ChatQueryRequest, ChatQueryResponse, CitationSchema
from app.schemas.common import APIResponse

router = APIRouter(prefix="/chat", tags=["chat"])
logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Keyword retrieval from PostgreSQL  (kept as fallback)
# ─────────────────────────────────────────────────────────────────────────────

_STOP_WORDS = {
    "what", "when", "where", "which", "with", "this", "that", "from",
    "have", "will", "does", "into", "about", "your", "there", "their",
    "were", "been", "being", "would", "could", "should", "then", "than",
}


async def _retrieve_chunks_keyword(
    db: AsyncSession,
    question: str,
    document_ids: Optional[list[str]],
    top_k: int = 5,
) -> list[DocumentChunk]:
    """
    Retrieve relevant chunks from PostgreSQL using keyword ILIKE search.

    Scoring: rank chunks by number of keyword hits.
    Fallback: return first N chunks when no keywords match.
    """
    words = [w.strip("?.,!:;'\"") for w in question.lower().split()]
    keywords = [w for w in words if len(w) >= 4 and w not in _STOP_WORDS][:8]

    base_query = select(DocumentChunk)

    if document_ids:
        base_query = base_query.where(DocumentChunk.document_id.in_(document_ids))
    else:
        # Only search chunks from READY documents
        ready_ids_result = await db.execute(
            select(Document.id).where(Document.status == "READY")
        )
        ready_ids = ready_ids_result.scalars().all()
        if ready_ids:
            base_query = base_query.where(DocumentChunk.document_id.in_(ready_ids))

    if keywords:
        filters = [DocumentChunk.text.ilike(f"%{kw}%") for kw in keywords]
        candidate_query = (
            base_query
            .where(or_(*filters))
            .order_by(DocumentChunk.chunk_index)
            .limit(top_k * 4)
        )
    else:
        candidate_query = base_query.order_by(DocumentChunk.chunk_index).limit(top_k)

    candidates = (await db.execute(candidate_query)).scalars().all()

    if not candidates:
        # No keyword matches — return empty rather than dumping random chunks
        return []

    # Score and rank
    def _score(c: DocumentChunk) -> int:
        t = c.text.lower()
        return sum(1 for kw in keywords if kw in t)

    scored = sorted(candidates, key=_score, reverse=True)

    # Only keep chunks that actually match at least one keyword
    matched = [c for c in scored if _score(c) > 0]
    return (matched if matched else scored)[:top_k]


# ─────────────────────────────────────────────────────────────────────────────
# Vector (semantic) retrieval from ChromaDB
# ─────────────────────────────────────────────────────────────────────────────

async def _retrieve_chunks_vector(
    question: str,
    document_ids: Optional[list[str]],
    top_k: int,
    min_score: float,
    db: AsyncSession = None,
) -> list:
    """Semantic search via ChromaDB. Returns list[SearchResult] or [] on failure."""
    try:
        from app.services.embedding.factory import get_embedding_provider
        from app.services.vector_store.factory import get_vector_store

        import time
        embedding_provider = get_embedding_provider()
        t0 = time.perf_counter()
        query_embedding = embedding_provider.embed_text(question)
        logger.debug("chat.query_embed_ms", ms=round((time.perf_counter() - t0) * 1000, 1))
        vector_store = get_vector_store()
        t1 = time.perf_counter()
        results = await vector_store.search(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_doc_ids=document_ids,
        )
        logger.debug("chat.vector_search_ms", ms=round((time.perf_counter() - t1) * 1000, 1))

        # Filter by score
        results = [r for r in results if r.score >= min_score]

        # Filter out stale vectors whose document was deleted from PostgreSQL
        if results and db is not None:
            candidate_doc_ids = list({r.document_id for r in results})
            existing = (await db.execute(
                select(Document.id).where(Document.id.in_(candidate_doc_ids))
            )).scalars().all()
            existing_set = set(existing)
            stale = {d for d in candidate_doc_ids if d not in existing_set}
            if stale:
                logger.warning("chat.stale_vectors_filtered", stale_doc_ids=list(stale))
                results = [r for r in results if r.document_id not in stale]

        return results
    except Exception as exc:
        logger.warning("chat.vector_search_failed", error=str(exc)[:200])
        return []


# ─────────────────────────────────────────────────────────────────────────────
# Dispatcher — tries vector search first, falls back to keyword search
# ─────────────────────────────────────────────────────────────────────────────

async def _retrieve_chunks(
    db: AsyncSession,
    question: str,
    document_ids: Optional[list[str]],
    top_k: int,
) -> tuple:
    """Try vector search first. Only fall back to keyword if vector search is unavailable."""
    settings = get_settings()
    vector_results = await _retrieve_chunks_vector(
        question=question,
        document_ids=document_ids,
        top_k=settings.top_k_dense,
        min_score=settings.min_retrieval_score,
        db=db,
    )
    if vector_results:
        return vector_results, "vector_chromadb"

    # Only use keyword fallback when ChromaDB is completely unavailable (empty collection),
    # NOT when it returned results below the score threshold.
    # This prevents irrelevant documents showing up as sources.
    keyword_results = await _retrieve_chunks_keyword(
        db=db,
        question=question,
        document_ids=document_ids,
        top_k=top_k,
    )
    # Keyword fallback only triggers abstain — don't use it to generate answers
    # from loosely-matched chunks. Return empty to trigger proper abstention.
    if keyword_results:
        return [], "keyword_no_match_abstain"
    return [], "no_results"


# ─────────────────────────────────────────────────────────────────────────────
# Context builder — handles both SearchResult and DocumentChunk
# ─────────────────────────────────────────────────────────────────────────────

def _build_context(chunks: list, doc_names: dict[str, str]) -> str:
    """Format retrieved chunks into a numbered context block for the LLM.

    Limits each chunk to 400 chars so flan-t5-base's 512-token prompt
    budget isn't exhausted before the question is reached.
    """
    parts = []
    for i, chunk in enumerate(chunks, 1):
        if hasattr(chunk, "metadata") and isinstance(chunk.metadata, dict):
            # SearchResult from ChromaDB
            name = chunk.metadata.get("filename", "Unknown document")
            page = chunk.metadata.get("page_number")
            section = chunk.metadata.get("section")
            text = chunk.text
        else:
            # DocumentChunk ORM instance (keyword fallback)
            name = doc_names.get(chunk.document_id, "Unknown document")
            page = chunk.page_number
            section = chunk.section
            text = chunk.text

        page_str = f" (page {page})" if page else ""
        section_str = f" — {section}" if section else ""
        # Truncate each chunk to 400 chars to stay within flan-t5 token budget
        text_preview = text[:400] + ("..." if len(text) > 400 else "")
        parts.append(f"[{i}] {name}{page_str}{section_str}: {text_preview}")
    return " | ".join(parts)


# ─────────────────────────────────────────────────────────────────────────────
# Main endpoint
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/query", response_model=APIResponse[ChatQueryResponse])
async def query(
    request: ChatQueryRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Submit a question and receive a grounded answer with citations.

    No API key required — local LLM loads on first request
    (pre-loaded at startup if model files exist).
    """
    settings = get_settings()
    t_start = time.perf_counter()

    # No API key required — local LLM loads on first request
    # (pre-loaded at startup if model files exist)

    logger.info(
        "chat.query_started",
        question_length=len(request.question),
        has_document_ids=bool(request.document_ids),
        conversation_id=request.conversation_id,
    )

    # ── 1. Load or create conversation ──────────────────
    conversation: Optional[Conversation] = None
    if request.conversation_id:
        result = await db.execute(
            select(Conversation).where(Conversation.id == request.conversation_id)
        )
        conversation = result.scalar_one_or_none()

    if conversation is None:
        conversation = Conversation(
            id=str(uuid.uuid4()),
            title=request.question[:80],
            document_ids=request.document_ids or [],
        )
        db.add(conversation)
        await db.flush()

    # ── 2. Retrieve relevant chunks ──────────────────────
    results, retrieval_method = await _retrieve_chunks(
        db,
        question=request.question,
        document_ids=request.document_ids,
        top_k=settings.top_k_final,
    )

    # ── 3. Abstention / context / LLM ────────────────────
    abstained = False

    # Abstain when no results, or when retrieval method signals no match
    no_results = (
        len(results) < settings.min_evidence_chunks
        or retrieval_method in ("keyword_no_match_abstain", "no_results")
    )

    if no_results:
        answer = (
            "I could not find relevant information in the uploaded documents "
            "to answer this question. Please ask something related to the "
            "content of your uploaded documents."
        )
        abstained = True
        doc_names: dict[str, str] = {}
        retrieval_meta = {
            "chunks_retrieved": 0,
            "retrieval_method": retrieval_method,
        }

    else:
        # Build doc_names map — SearchResult already carries filename in metadata
        doc_id_set = list({r.document_id for r in results})
        docs = (
            await db.execute(select(Document).where(Document.id.in_(doc_id_set)))
        ).scalars().all()
        doc_names = {d.id: d.original_name for d in docs}

        context = _build_context(results, doc_names)

        from app.services.llm import get_llm_provider
        try:
            provider = get_llm_provider()
            llm_response = await provider.generate(
                question=request.question,
                context=context,
            )
            answer = llm_response.answer
            retrieval_meta = {
                "chunks_retrieved": len(results),
                "retrieval_method": retrieval_method,
                "llm_provider": llm_response.provider,
                "llm_model": llm_response.model,
                "input_tokens": llm_response.input_tokens,
                "output_tokens": llm_response.output_tokens,
            }
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={
                    "success": False, "data": None,
                    "error": {"code": "LLM_ERROR", "message": str(exc)},
                },
            )

    # ── 4. Persist user message ──────────────────────────
    user_msg = Message(
        id=str(uuid.uuid4()),
        conversation_id=conversation.id,
        role="user",
        content=request.question,
        message_metadata={"document_ids": request.document_ids},
    )
    db.add(user_msg)
    await db.flush()

    # ── 5. Persist assistant message ─────────────────────
    # Build chunk_ids list regardless of result type
    if abstained:
        chunk_ids_for_meta: list[str] = []
    else:
        chunk_ids_for_meta = [
            (r.chunk_id if hasattr(r, "chunk_id") else r.id)
            for r in results
        ]

    assistant_msg_id = str(uuid.uuid4())
    assistant_msg = Message(
        id=assistant_msg_id,
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        message_metadata={"chunk_ids": chunk_ids_for_meta},
    )
    db.add(assistant_msg)
    await db.flush()

    # ── 6. Build + persist citations ─────────────────────
    citation_schemas: list[CitationSchema] = []

    if not abstained:
        for i, result in enumerate(results, 1):
            if hasattr(result, "metadata") and isinstance(result.metadata, dict):
                # SearchResult from ChromaDB
                cit = Citation(
                    id=str(uuid.uuid4()),
                    message_id=assistant_msg_id,
                    document_id=result.document_id,
                    chunk_id=result.chunk_id,
                    citation_index=i,
                    page_number=result.metadata.get("page_number"),
                    section=result.metadata.get("section") or None,
                    source_text=result.text[:500],
                    relevance_score=result.score,
                )
                db.add(cit)
                citation_schemas.append(
                    CitationSchema(
                        citation_id=i,
                        document_id=result.document_id,
                        document_name=result.metadata.get("filename", "Unknown"),
                        chunk_id=result.chunk_id,
                        page_number=result.metadata.get("page_number"),
                        section=result.metadata.get("section") or None,
                        source_text=result.text[:500],
                        relevance_score=result.score,
                    )
                )
            else:
                # DocumentChunk ORM instance (keyword fallback)
                cit = Citation(
                    id=str(uuid.uuid4()),
                    message_id=assistant_msg_id,
                    document_id=result.document_id,
                    chunk_id=result.id,
                    citation_index=i,
                    page_number=result.page_number,
                    section=result.section,
                    source_text=result.text[:500],
                    relevance_score=None,
                )
                db.add(cit)
                citation_schemas.append(
                    CitationSchema(
                        citation_id=i,
                        document_id=result.document_id,
                        document_name=doc_names.get(result.document_id, "Unknown"),
                        chunk_id=result.id,
                        page_number=result.page_number,
                        section=result.section,
                        source_text=result.text[:500],
                        relevance_score=None,
                    )
                )

    await db.commit()

    logger.info(
        "chat.query_completed",
        conversation_id=conversation.id,
        chunks_used=len(results) if not abstained else 0,
        retrieval_method=retrieval_method,
        answer_length=len(answer),
    )

    logger.info("[PERF] Total chat request", seconds=round(time.perf_counter() - t_start, 2))

    return APIResponse.ok(
        ChatQueryResponse(
            conversation_id=conversation.id,
            message_id=assistant_msg_id,
            answer=answer,
            citations=citation_schemas,
            abstained=abstained,
            retrieval_metadata=retrieval_meta,
        )
    )
