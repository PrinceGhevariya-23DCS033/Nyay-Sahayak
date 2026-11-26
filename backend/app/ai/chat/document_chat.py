"""
Module 2 — Chat: Document Chat
Combines Module 1 document retrieval with legal research for document-grounded Q&A.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ai.query_rewriter import query_rewriter
from app.ai.rag.document_rag import document_rag
from app.ai.legal_research_planner import legal_research_planner
from app.ai.rag.legal_rag import legal_rag
from app.ai.context_builder import context_builder
from app.ai.citation_validator import citation_validator
from app.ai.models.model_router import model_router
from app.ai.chat.memory import conversation_memory
from app.security.input_sanitizer import input_sanitizer
from app.security.output_guard import output_guard
from app.models.legal_models import MessageRole

logger = logging.getLogger(__name__)


class DocumentChatEngine:
    """
    Document-grounded legal chat.
    Reuses Module 1's document processing (no OCR duplication).
    Combines document clauses with relevant Indian law when needed.
    """

    def chat(
        self,
        message: str,
        document_id: int,
        conversation_id: Optional[int] = None,
        user_id: int = None,
        state: Optional[str] = None,
        language: str = "en",
        db: Session = None,
    ) -> Dict[str, Any]:

        import uuid, time
        request_id = str(uuid.uuid4())[:8]
        t_start = time.time()

        # 1. Sanitize
        sanitized = input_sanitizer.sanitize_user_input(message, user_id=user_id, request_id=request_id)
        clean_msg = sanitized.text

        # 2. Get/create conversation
        conv = conversation_memory.get_or_create(
            db, user_id=user_id, conversation_id=conversation_id,
            document_id=document_id, state=state, language=language,
        )
        history = conversation_memory.get_recent_messages(db, conv.id)

        # 3. Save user message
        conversation_memory.add_message(db, conv.id, MessageRole.USER, clean_msg)

        # 4. Query rewrite for follow-ups
        rewritten = query_rewriter.rewrite(clean_msg, history)

        # 5. Document retrieval (Layer 2)
        clauses = document_rag.retrieve(rewritten, document_id=document_id, top_k=5)

        # 6. Decide if legal research is needed
        # Heuristic: if question asks about legal validity, enforceability, rights, obligations
        legal_keywords = [
            "enforceable", "valid", "illegal", "rights", "liable", "penalty",
            "breach", "act", "section", "court", "law", "legal", "challenge",
        ]
        needs_legal = any(kw in rewritten.lower() for kw in legal_keywords)

        acts, judgments, const_refs = [], [], []
        if needs_legal:
            plan = legal_research_planner.plan(rewritten, state=state, language=language)
            retrieved = legal_rag.retrieve_sync(plan, db=db)
            acts = retrieved.get("acts", [])
            judgments = retrieved.get("judgments", [])
            const_refs = retrieved.get("constitutional_refs", [])
            # Citation validate
            judgments = citation_validator.filter_judgments(judgments, judgments)

        # 7. Build context
        messages = context_builder.build_guidance_context(
            user_situation=rewritten,
            acts=acts if needs_legal else [],
            judgments=judgments,
            constitutional_refs=const_refs if const_refs else None,
            document_clauses=clauses,
            conversation_history=history,
            state=state,
            language=language,
        )

        # 8. LLM
        task = "document_chat" if not needs_legal else "guidance"
        result = model_router.invoke(messages, task_type=task)
        answer = result.get("content", "")

        # 9. Output guard
        safe_answer, _ = output_guard.validate(answer, user_id=user_id, request_id=request_id)

        # 10. Save assistant message
        sources_used = [{"url": c.get("metadata", {}).get("url", ""), "type": "document_clause"} for c in clauses]
        conversation_memory.add_message(
            db, conv.id, MessageRole.ASSISTANT, safe_answer,
            sources_used=sources_used,
        )

        latency_ms = int((time.time() - t_start) * 1000)

        return {
            "conversation_id": conv.id,
            "answer": safe_answer,
            "document_clauses_used": len(clauses),
            "legal_sources_used": len(acts) + len(judgments),
            "acts": [{"act": a.get("act_name", ""), "url": a.get("url", "")} for a in acts],
            "judgments": [{"case_name": j.get("case_name", ""), "url": j.get("source_url", "")} for j in judgments],
            "latency_ms": latency_ms,
            "warning": sanitized.warning,
        }


document_chat_engine = DocumentChatEngine()
