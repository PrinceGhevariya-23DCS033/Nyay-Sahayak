"""
Module 2 — Chat: Legal Chat (general, no document)
Conversational legal guidance with full research pipeline.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ai.guidance_engine import guidance_engine
from app.ai.query_rewriter import query_rewriter
from app.ai.chat.memory import conversation_memory
from app.security.input_sanitizer import input_sanitizer
from app.models.legal_models import MessageRole

logger = logging.getLogger(__name__)


class LegalChatEngine:
    """
    General legal guidance chat (no specific document).
    Uses the full guidance engine pipeline for each message.
    Maintains conversation context for follow-up questions.
    """

    def chat(
        self,
        message: str,
        conversation_id: Optional[int] = None,
        user_id: int = None,
        state: Optional[str] = None,
        language: str = "en",
        db: Session = None,
    ) -> Dict[str, Any]:

        import uuid
        request_id = str(uuid.uuid4())[:8]

        # Sanitize
        sanitized = input_sanitizer.sanitize_user_input(message, user_id=user_id, request_id=request_id)
        clean_msg = sanitized.text

        # Get/create conversation
        conv = conversation_memory.get_or_create(
            db, user_id=user_id,
            conversation_id=conversation_id,
            state=state, language=language,
        )
        history = conversation_memory.get_recent_messages(db, conv.id)

        # Save user message
        conversation_memory.add_message(db, conv.id, MessageRole.USER, clean_msg)

        # Rewrite follow-up questions
        rewritten = query_rewriter.rewrite(clean_msg, history)

        # Run full guidance pipeline
        result = guidance_engine.analyze(
            situation=rewritten,
            state=state,
            language=language,
            conversation_history=history,
            user_id=user_id,
            db=db,
        )

        answer = result.get("summary", "")

        # Save assistant message
        conversation_memory.add_message(
            db, conv.id, MessageRole.ASSISTANT, answer,
            sources_used=result.get("sources", []),
            confidence=result.get("confidence", 0.0),
        )

        # Update conversation legal context
        conversation_memory.update_legal_context(
            db, conv.id,
            legal_context={
                "legal_issues": result.get("legal_issues", []),
                "relevant_laws": result.get("relevant_laws", []),
            },
            retrieved_sources=result.get("sources", []),
        )

        return {
            "conversation_id": conv.id,
            "request_id": result.get("request_id"),
            "answer": answer,
            "legal_issues": result.get("legal_issues", []),
            "relevant_laws": result.get("relevant_laws", []),
            "judgments": result.get("judgments", []),
            "action_plan": result.get("action_plan", []),
            "questions_to_clarify": result.get("questions_to_clarify", []),
            "confidence": result.get("confidence", 0.0),
            "sources": result.get("sources", []),
            "limitations": result.get("limitations", []),
            "latency_ms": result.get("latency_ms", 0),
            "warning": sanitized.warning,
        }


legal_chat_engine = LegalChatEngine()
