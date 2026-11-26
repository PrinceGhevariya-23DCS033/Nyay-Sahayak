"""
Module 2 — Security: Audit Logger
Logs every security-relevant event WITHOUT logging raw document content.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

logger = logging.getLogger("nyaysahayak.security.audit")


class AuditLogger:
    """
    Structured security audit log. Separate from application log.
    Never logs: raw document text, Aadhaar, PAN, bank details.
    """

    def log(
        self,
        event_type: str,
        severity: str,
        user_id: Optional[int],
        details: Dict[str, Any],
        request_id: Optional[str] = None,
    ):
        record = {
            "audit_id": str(uuid.uuid4())[:8],
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": event_type,
            "severity": severity,
            "user_id": user_id,
            "request_id": request_id,
            "details": details,
        }
        # Use WARNING+ for security events so they appear in standard log infra
        if severity in ("critical", "high"):
            logger.warning("SECURITY_AUDIT %s", json.dumps(record))
        elif severity == "medium":
            logger.info("SECURITY_AUDIT %s", json.dumps(record))
        else:
            logger.debug("SECURITY_AUDIT %s", json.dumps(record))

    def injection_attempt(self, source: str, pattern: str, user_id: Optional[int], request_id: str):
        self.log("PROMPT_INJECTION_ATTEMPT", "high", user_id, {
            "source": source,  # "user_input" | "document" | "retrieved_content"
            "pattern_matched": pattern[:100],
        }, request_id)

    def pii_detected(self, pii_type: str, location: str, user_id: Optional[int], request_id: str):
        self.log("PII_DETECTED", "medium", user_id, {
            "pii_type": pii_type,
            "location": location,
            # Never log the actual PII value
        }, request_id)

    def rate_abuse(self, reason: str, ip: Optional[str], user_id: Optional[int], request_id: str):
        self.log("RATE_ABUSE_DETECTED", "medium", user_id, {
            "reason": reason,
            "ip": ip,
        }, request_id)

    def output_guard_blocked(self, reason: str, user_id: Optional[int], request_id: str):
        self.log("OUTPUT_BLOCKED", "high", user_id, {
            "reason": reason,
        }, request_id)

    def system_prompt_extraction_attempt(self, user_id: Optional[int], request_id: str):
        self.log("SYSTEM_PROMPT_EXTRACTION", "critical", user_id, {
            "note": "User attempted to extract system prompt or internal config.",
        }, request_id)


audit_logger = AuditLogger()
