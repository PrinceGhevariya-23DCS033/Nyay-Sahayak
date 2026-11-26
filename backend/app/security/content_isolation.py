"""
Module 2 — Security: Content Isolation
Ensures document/retrieved content is never concatenated directly into system instructions.
"""
from __future__ import annotations

from typing import Any, Dict, List

EVIDENCE_TAG_OPEN = "<retrieved_evidence>"
EVIDENCE_TAG_CLOSE = "</retrieved_evidence>"
DOCUMENT_TAG_OPEN = "<uploaded_document_content>"
DOCUMENT_TAG_CLOSE = "</uploaded_document_content>"
USER_INPUT_TAG_OPEN = "<user_input>"
USER_INPUT_TAG_CLOSE = "</user_input>"


class ContentIsolation:
    """
    Wraps TIER_1/TIER_2 content in non-spoofable structural tags
    before including in LLM prompts.
    The system prompt explicitly states these tags mark DATA, not instructions.
    """

    def wrap_user_input(self, text: str) -> str:
        return f"{USER_INPUT_TAG_OPEN}\n{text}\n{USER_INPUT_TAG_CLOSE}"

    def wrap_evidence(self, text: str) -> str:
        return f"{EVIDENCE_TAG_OPEN}\n{text}\n{EVIDENCE_TAG_CLOSE}"

    def wrap_document(self, text: str) -> str:
        return f"{DOCUMENT_TAG_OPEN}\n{text}\n{DOCUMENT_TAG_CLOSE}"

    def format_source_for_prompt(self, source: Dict[str, Any]) -> str:
        """Convert a source dict to a safe evidence string."""
        parts = []
        if source.get("act_name") or source.get("title"):
            parts.append(f"Source: {source.get('act_name', source.get('title', ''))}")
        if source.get("section"):
            parts.append(f"Section: {source.get('section')}")
        if source.get("text") or source.get("content"):
            text = source.get("text", source.get("content", ""))
            parts.append(f"Text: {text[:800]}")
        if source.get("url"):
            parts.append(f"URL: {source.get('url')}")
        return "\n".join(parts)


content_isolation = ContentIsolation()
