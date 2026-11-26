"""
Module 2 — Query Rewriter
Converts follow-up questions into standalone legal research queries
using conversation context.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

from langchain_core.messages import SystemMessage, HumanMessage

from app.ai.models.model_router import model_router

logger = logging.getLogger(__name__)

REWRITER_SYSTEM = """You are a legal query rewriter for an Indian legal research system.

Given:
1. A conversation history (previous messages).
2. A follow-up question that may use pronouns or references (e.g., "it", "that clause", "the penalty").

Your task:
- Rewrite the follow-up question into a fully self-contained, unambiguous legal research query.
- Keep it in the same language as the user's question.
- Preserve Indian legal terminology accurately.
- Do NOT answer the question — only rewrite it.
- Output ONLY the rewritten query as plain text (no explanation, no JSON).

Example:
Previous: "Can my landlord deduct painting charges from the security deposit?"
Follow-up: "Can I challenge it?"
Rewritten: "Can a tenant challenge the landlord's deduction of painting charges from the security deposit under applicable Indian tenancy law and the rental agreement?"
"""


def _format_history(messages: List[Dict[str, str]], limit: int = 6) -> str:
    """Format last N messages as readable context."""
    recent = messages[-limit:] if len(messages) > limit else messages
    lines = []
    for m in recent:
        role = m.get("role", "user").capitalize()
        content = m.get("content", "")[:300]
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


class QueryRewriter:

    def rewrite(
        self,
        current_question: str,
        conversation_history: List[Dict[str, str]],
    ) -> str:
        """
        Returns a standalone query. Falls back to original question if LLM fails.
        """
        if not conversation_history:
            return current_question

        # Only rewrite if the question is short and likely a follow-up
        if len(current_question.split()) > 20:
            return current_question

        history_text = _format_history(conversation_history)
        prompt = (
            f"Conversation history:\n{history_text}\n\n"
            f"Follow-up question: {current_question}\n\n"
            f"Rewritten standalone query:"
        )

        result = model_router.invoke(
            messages=[
                SystemMessage(content=REWRITER_SYSTEM),
                HumanMessage(content=prompt),
            ],
            task_type="query_rewriting",
        )

        content = result.get("content", "").strip()
        if content and len(content) > 5:
            # Clean up if LLM adds quotes or labels
            content = re.sub(r'^["\'](.*)["\']$', r'\1', content.strip())
            logger.info("Query rewritten: '%s' → '%s'", current_question[:60], content[:80])
            return content

        return current_question


# Singleton
query_rewriter = QueryRewriter()
