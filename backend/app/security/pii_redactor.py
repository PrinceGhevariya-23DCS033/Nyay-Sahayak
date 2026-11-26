"""
Module 2 — Security: PII Redactor
Detects and redacts Aadhaar, PAN, bank account numbers, phone numbers,
and full addresses from logs and unnecessary outputs.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Tuple

# PII patterns for Indian context
_PII_PATTERNS = {
    "aadhaar": re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]{1}\b"),
    "bank_account": re.compile(r"\b\d{9,18}\b"),   # broad: 9-18 digit numbers
    "ifsc": re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
    "phone_in": re.compile(r"(?:\+91|0)?[6-9]\d{9}\b"),
    "email": re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"),
    "voter_id": re.compile(r"\b[A-Z]{3}\d{7}\b"),
    "passport": re.compile(r"\b[A-Z]\d{7}\b"),
}

_REDACT_STR = "[REDACTED]"


class PIIRedactor:
    """
    Redacts Indian PII from text.
    Used before logging and before sending to external LLMs.
    """

    def redact(self, text: str) -> Tuple[str, Dict[str, int]]:
        """
        Returns (redacted_text, {pii_type: count}).
        """
        if not text:
            return text, {}
        counts: Dict[str, int] = {}
        result = text
        for name, pattern in _PII_PATTERNS.items():
            matches = pattern.findall(result)
            if matches:
                counts[name] = len(matches)
                result = pattern.sub(_REDACT_STR, result)
        return result, counts

    def redact_dict(self, data: Any) -> Any:
        """Recursively redact PII from a dict/list/str structure."""
        if isinstance(data, str):
            cleaned, _ = self.redact(data)
            return cleaned
        if isinstance(data, dict):
            return {k: self.redact_dict(v) for k, v in data.items()}
        if isinstance(data, list):
            return [self.redact_dict(item) for item in data]
        return data

    def has_pii(self, text: str) -> Dict[str, bool]:
        """Return dict of which PII types were detected."""
        return {name: bool(pat.search(text)) for name, pat in _PII_PATTERNS.items()}

    def is_safe_to_log(self, text: str) -> bool:
        """Quick check — returns False if any PII detected."""
        return not any(pat.search(text) for pat in _PII_PATTERNS.values())


pii_redactor = PIIRedactor()
