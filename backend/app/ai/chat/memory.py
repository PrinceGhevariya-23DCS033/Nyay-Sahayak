"""
Module 2 — Chat: Conversation Memory
Stores and retrieves conversation state.
Uses contextual retrieval — does NOT dump entire history to LLM.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.legal_models import Conversation, ConversationMessage, MessageRole

logger = logging.getLogger(__name__)

MAX_HISTORY_FOR_CONTEXT = 6  # Last 6 turns sent to LLM for context


class ConversationMemory:
    """
    Manages conversation state in the database.
    Retrieves only the most recent relevant turns for LLM context.
    """

    def get_or_create(
        self,
        db: Session,
        user_id: int,
        conversation_id: Optional[int] = None,
        document_id: Optional[int] = None,
        state: Optional[str] = None,
        language: str = "en",
    ) -> Conversation:
        if conversation_id:
            conv = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            ).first()
            if conv:
                return conv

        conv = Conversation(
            user_id=user_id,
            document_id=document_id,
            state=state,
            language=language,
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
        logger.info("Created conversation id=%d user=%d", conv.id, user_id)
        return conv

    def add_message(
        self,
        db: Session,
        conversation_id: int,
        role: MessageRole,
        content: str,
        sources_used: Optional[List[Dict]] = None,
        confidence: Optional[float] = None,
    ) -> ConversationMessage:
        msg = ConversationMessage(
            conversation_id=conversation_id,
            role=role,
            content=content,
            sources_used=sources_used or [],
            confidence=confidence,
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg

    def get_recent_messages(
        self,
        db: Session,
        conversation_id: int,
        limit: int = MAX_HISTORY_FOR_CONTEXT,
    ) -> List[Dict[str, str]]:
        """
        Returns last N messages as list of {role, content} dicts.
        For LLM context — contextual retrieval, not full history.
        """
        msgs = (
            db.query(ConversationMessage)
            .filter(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.created_at.desc())
            .limit(limit)
            .all()
        )
        msgs.reverse()  # chronological order
        return [{"role": m.role.value, "content": m.content} for m in msgs]

    def get_conversation(
        self, db: Session, conversation_id: int, user_id: int
    ) -> Optional[Conversation]:
        return db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        ).first()

    def update_legal_context(
        self,
        db: Session,
        conversation_id: int,
        legal_context: Dict[str, Any],
        retrieved_sources: Optional[List[Dict]] = None,
    ):
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conv:
            conv.legal_context = legal_context
            if retrieved_sources is not None:
                conv.retrieved_sources = retrieved_sources
            try:
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.warning("Failed to update legal context: %s", exc)


conversation_memory = ConversationMemory()
