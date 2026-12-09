"""
Conversation history API endpoints.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_db
from app.core.logging import get_logger
from app.db.models.conversation import Conversation, Message
from app.db.models.citation import Citation
from app.schemas.chat import CitationSchema
from app.schemas.common import APIResponse
from app.schemas.conversation import ConversationDetail, ConversationSummary, MessageSchema

router = APIRouter(prefix="/conversations", tags=["conversations"])
logger = get_logger(__name__)


@router.get("", response_model=APIResponse[list[ConversationSummary]])
async def list_conversations(db: AsyncSession = Depends(get_db)):
    """List all conversations with message counts."""
    # Get conversations with message count
    result = await db.execute(
        select(Conversation).order_by(Conversation.created_at.desc())
    )
    conversations = result.scalars().all()

    summaries = []
    for conv in conversations:
        count_result = await db.execute(
            select(func.count(Message.id)).where(Message.conversation_id == conv.id)
        )
        msg_count = count_result.scalar_one()
        summaries.append(
            ConversationSummary(
                id=conv.id,
                title=conv.title,
                document_ids=conv.document_ids,
                message_count=msg_count,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
            )
        )

    return APIResponse.ok(summaries)


@router.get("/{conversation_id}", response_model=APIResponse[ConversationDetail])
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a conversation with all its messages and citations."""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    # Load messages
    msgs_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )
    messages = msgs_result.scalars().all()

    # Load citations for each assistant message
    message_schemas = []
    for msg in messages:
        citations: list[CitationSchema] = []
        if msg.role == "assistant":
            cit_result = await db.execute(
                select(Citation).where(Citation.message_id == msg.id).order_by(Citation.citation_index)
            )
            for cit in cit_result.scalars().all():
                # Get document name
                from app.db.models.document import Document
                doc_result = await db.execute(
                    select(Document.original_name).where(Document.id == cit.document_id)
                )
                doc_name = doc_result.scalar_one_or_none() or "Unknown"
                citations.append(
                    CitationSchema(
                        citation_id=cit.citation_index,
                        document_id=cit.document_id,
                        document_name=doc_name,
                        chunk_id=cit.chunk_id,
                        page_number=cit.page_number,
                        section=cit.section,
                        source_text=cit.source_text,
                        relevance_score=cit.relevance_score,
                    )
                )
        message_schemas.append(
            MessageSchema(
                id=msg.id,
                role=msg.role,
                content=msg.content,
                citations=citations,
                created_at=msg.created_at,
            )
        )

    return APIResponse.ok(
        ConversationDetail(
            id=conv.id,
            title=conv.title,
            document_ids=conv.document_ids,
            messages=message_schemas,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
    )


@router.delete("/{conversation_id}", response_model=APIResponse[dict])
async def delete_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a conversation and all its messages."""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    await db.delete(conv)
    await db.commit()
    logger.info("conversation.deleted", conversation_id=conversation_id)
    return APIResponse.ok({"message": "Conversation deleted", "id": conversation_id})
