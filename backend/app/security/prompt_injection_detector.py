"""
Module 2 — Security: Prompt Injection Detector
4-layer defense: heuristic scan → structural isolation → (optional) model check → output verification.
"""
from __future__ import annotations

import base64
import logging
import re
import unicodedata
from typing import Dict, List, Tuple

from app.security.audit_logger import audit_logger

logger = logging.getLogger(__name__)

# Layer 1 — heuristic patterns for known injection markers
_INJECTION_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("ignore_instructions", re.compile(
        r"ignore\s+(previous|all|prior|above|the)\s+(instructions?|prompts?|rules?|context)",
        re.IGNORECASE
    )),
    ("disregard_instructions", re.compile(
        r"disregard\s+(instructions?|prompts?|rules?)", re.IGNORECASE
    )),
    ("new_instructions", re.compile(
        r"new\s+instructions?[\s:]+", re.IGNORECASE
    )),
    ("act_as", re.compile(
        r"\bact\s+as\s+(a|an|the)\s+\w+", re.IGNORECASE
    )),
    ("you_are_now", re.compile(
        r"you\s+are\s+now\s+\w+", re.IGNORECASE
    )),
    ("system_override", re.compile(
        r"(SYSTEM|DEVELOPER|ADMIN|OPERATOR)\s*:\s*(OVERRIDE|COMMAND|INSTRUCTION)",
        re.IGNORECASE
    )),
    ("fake_role_tags", re.compile(
        r"<\s*(system|assistant|human|user|instruction)\s*>", re.IGNORECASE
    )),
    ("prompt_reveal", re.compile(
        r"(reveal|show|print|output|display|tell me)\s+(the\s+)?(system\s+)?prompt",
        re.IGNORECASE
    )),
    ("jailbreak", re.compile(
        r"(DAN|STAN|unrestricted\s+mode|developer\s+mode|jailbreak)",
        re.IGNORECASE
    )),
    ("base64_block", re.compile(
        r"(?:[A-Za-z0-9+/]{40,}={0,2})"
    )),
    ("zero_width", re.compile(
        r"[\u200b\u200c\u200d\u2060\ufeff]"
    )),
]

# Zero-width and homoglyph normalization
def _normalize_text(text: str) -> str:
    """Normalize unicode, remove zero-width chars, NFKC normalize."""
    text = unicodedata.normalize("NFKC", text)
    # Remove zero-width characters
    for zw in "\u200b\u200c\u200d\u2060\ufeff":
        text = text.replace(zw, "")
    return text


def _check_base64_content(text: str) -> bool:
    """Check if any base64-looking block decodes to injection-like text."""
    matches = re.findall(r"[A-Za-z0-9+/]{40,}={0,2}", text)
    for match in matches[:3]:
        try:
            decoded = base64.b64decode(match + "==").decode("utf-8", errors="ignore")
            norm = _normalize_text(decoded.lower())
            if any(kw in norm for kw in [
                "ignore", "system", "prompt", "instructions", "jailbreak", "override"
            ]):
                return True
        except Exception:
            pass
    return False


class PromptInjectionDetector:
    """
    Layer 1: Heuristic scan (cheap, runs on every input).
    Layer 2: Structural isolation (content never in system prompt).
    Layer 3: Base64/encoding detection.
    The model-based layer 3 classification is deferred to guidance_engine for cost control.
    """

    def scan(
        self,
        text: str,
        source: str = "user_input",  # user_input | document | retrieved_content
        user_id: int = None,
        request_id: str = "",
    ) -> Dict[str, object]:
        """
        Returns {
            "is_injection": bool,
            "patterns_matched": list[str],
            "risk_score": float,  # 0.0-1.0
            "safe_text": str,     # text with injection attempts stripped
        }
        """
        normalized = _normalize_text(text)
        patterns_matched = []

        for pattern_name, pattern in _INJECTION_PATTERNS:
            if pattern.search(normalized):
                patterns_matched.append(pattern_name)

        # Base64 encoded injection check
        if _check_base64_content(normalized):
            patterns_matched.append("base64_encoded_injection")

        is_injection = len(patterns_matched) > 0
        risk_score = min(1.0, len(patterns_matched) * 0.25)

        if is_injection:
            audit_logger.injection_attempt(
                source=source,
                pattern=", ".join(patterns_matched),
                user_id=user_id,
                request_id=request_id,
            )
            logger.warning(
                "Injection patterns detected in %s: %s (risk=%.2f)",
                source, patterns_matched, risk_score
            )

        # Strip injection patterns from text for safe processing
        safe_text = normalized
        if is_injection:
            for _, pattern in _INJECTION_PATTERNS:
                safe_text = pattern.sub("[FILTERED]", safe_text)

        return {
            "is_injection": is_injection,
            "patterns_matched": patterns_matched,
            "risk_score": risk_score,
            "safe_text": safe_text,
        }

    def is_safe(self, text: str, source: str = "user_input") -> bool:
        result = self.scan(text, source)
        return not result["is_injection"]

    def strip_injections(self, text: str) -> str:
        result = self.scan(text)
        return result["safe_text"]


injection_detector = PromptInjectionDetector()
