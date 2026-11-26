"""
Module 2 — Security: Input Sanitizer
First gate: trust-tier tagging, length limits, basic sanitization.
"""
from __future__ import annotations

import logging
import unicodedata
from dataclasses import dataclass
from enum import IntEnum
from typing import Optional

from app.core.config import get_settings
from app.security.prompt_injection_detector import injection_detector
from app.security.pii_redactor import pii_redactor

settings = get_settings()
logger = logging.getLogger(__name__)


class TrustTier(IntEnum):
    """Security trust tiers — distinct from SourceAuthorityTier."""
    TIER_0 = 0  # System prompts, developer instructions, validated config
    TIER_1 = 1  # Authenticated user's own free-text input
    TIER_2 = 2  # Uploaded documents, retrieved web content, OCR output, third-party APIs


MAX_SITUATION_LEN = 5000
MAX_DOCUMENT_TEXT_LEN = 50000
MAX_MESSAGE_LEN = 3000


@dataclass
class SanitizedInput:
    text: str
    trust_tier: TrustTier
    is_safe: bool
    injection_detected: bool
    pii_detected: bool
    original_length: int
    sanitized_length: int
    warning: Optional[str] = None


class InputSanitizer:
    """
    Gate 1: sanitize and trust-tier-tag every input before it enters the pipeline.
    - User free-text → TIER_1
    - Document content / retrieved data → TIER_2
    - Config / system → TIER_0
    """

    def sanitize_user_input(
        self,
        text: str,
        user_id: Optional[int] = None,
        request_id: str = "",
        max_len: int = MAX_SITUATION_LEN,
    ) -> SanitizedInput:
        return self._sanitize(text, TrustTier.TIER_1, "user_input", user_id, request_id, max_len)

    def sanitize_document_content(
        self,
        text: str,
        user_id: Optional[int] = None,
        request_id: str = "",
    ) -> SanitizedInput:
        return self._sanitize(text, TrustTier.TIER_2, "document", user_id, request_id, MAX_DOCUMENT_TEXT_LEN)

    def sanitize_retrieved_content(
        self,
        text: str,
        user_id: Optional[int] = None,
        request_id: str = "",
    ) -> SanitizedInput:
        return self._sanitize(text, TrustTier.TIER_2, "retrieved_content", user_id, request_id, MAX_DOCUMENT_TEXT_LEN)

    def _sanitize(
        self,
        text: str,
        tier: TrustTier,
        source: str,
        user_id: Optional[int],
        request_id: str,
        max_len: int,
    ) -> SanitizedInput:
        if not text:
            return SanitizedInput(
                text="", trust_tier=tier, is_safe=True,
                injection_detected=False, pii_detected=False,
                original_length=0, sanitized_length=0,
            )

        original_length = len(text)

        # Normalize unicode
        text = unicodedata.normalize("NFKC", text)

        # Truncate to limit
        if len(text) > max_len:
            text = text[:max_len]
            logger.warning("Input truncated to %d chars (was %d)", max_len, original_length)

        # Injection scan
        injection_result = injection_detector.scan(text, source, user_id, request_id)
        injection_detected = injection_result["is_injection"]

        # Use safe_text if injection found
        if injection_detected and tier == TrustTier.TIER_2:
            text = injection_result["safe_text"]

        # PII check
        pii_found = pii_redactor.has_pii(text)
        pii_detected = any(pii_found.values())
        if pii_detected and settings.PII_REDACTION_ENABLED:
            text, counts = pii_redactor.redact(text)
            logger.info("PII redacted in %s: %s", source, counts)

        warning = None
        if injection_detected:
            warning = (
                "Part of the input/document appears to contain instructions rather than "
                "legal content. I've ignored that portion and answered using the "
                "remaining verified information."
            )

        return SanitizedInput(
            text=text,
            trust_tier=tier,
            is_safe=True,  # we continue with safe_text even after injection
            injection_detected=injection_detected,
            pii_detected=pii_detected,
            original_length=original_length,
            sanitized_length=len(text),
            warning=warning,
        )


input_sanitizer = InputSanitizer()
