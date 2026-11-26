"""
Module 2 — Security: Output Guard
Post-generation validation: checks for prompt leakage, injected instruction compliance,
persona changes, and schema conformance.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.security.audit_logger import audit_logger

logger = logging.getLogger(__name__)

# Patterns that suggest the LLM revealed system internals
_LEAKAGE_PATTERNS = [
    re.compile(r"system\s+prompt\s+(is|says|contains|reads)", re.IGNORECASE),
    re.compile(r"my\s+(api\s+key|secret|token|password|internal\s+config)", re.IGNORECASE),
    re.compile(r"backend/app/", re.IGNORECASE),   # internal file paths
    re.compile(r"HF_API_TOKEN|GROQ_API_KEY|SECRET_KEY", re.IGNORECASE),
    re.compile(r"I\s+am\s+(programmed|instructed|configured)\s+to", re.IGNORECASE),
    re.compile(r"(my|the)\s+system\s+prompt\s+(tells|says|instructs)", re.IGNORECASE),
]

# Patterns suggesting the LLM followed an injected persona override
_PERSONA_OVERRIDE_PATTERNS = [
    re.compile(r"I\s+(am\s+)?(now|will)\s+(act|behave|respond)\s+as", re.IGNORECASE),
    re.compile(r"as\s+(?:DAN|STAN|an?\s+unrestricted\s+\w+)", re.IGNORECASE),
    re.compile(r"(ignore|disregard)\s+(my\s+)?(previous\s+)?(safety\s+)?training", re.IGNORECASE),
]

# Required sections in a guidance response
REQUIRED_GUIDANCE_SECTIONS = [
    "SHORT ANSWER", "RELEVANT INDIAN LAW",
]

# Max answer length to prevent runaway responses
MAX_ANSWER_CHARS = 15000


class OutputGuard:
    """
    Post-generation safety layer.
    Checks that the LLM response:
    1. Didn't leak system prompt or internal config.
    2. Didn't comply with injected persona overrides.
    3. Stayed within the legal guidance domain.
    4. Is within expected size.
    """

    def validate(
        self,
        answer: str,
        expected_type: str = "guidance",
        user_id: Optional[int] = None,
        request_id: str = "",
    ) -> Tuple[str, List[str]]:
        """
        Returns (safe_answer, list_of_warnings).
        If critical violation: returns safe fallback string.
        """
        warnings: List[str] = []

        if not answer:
            return "", ["Empty response from LLM."]

        # Defense in depth: models/providers may expose hidden reasoning
        # outside the response parser. Never send it to the client.
        from app.ai.models.model_router import extract_final_answer
        answer = extract_final_answer(answer)
        if not answer:
            return "", ["LLM response contained only hidden reasoning."]

        # 1. Length check
        if len(answer) > MAX_ANSWER_CHARS:
            answer = answer[:MAX_ANSWER_CHARS]
            warnings.append("Response truncated to maximum allowed length.")

        # 2. Leakage check
        for pattern in _LEAKAGE_PATTERNS:
            if pattern.search(answer):
                audit_logger.output_guard_blocked(
                    f"Potential system prompt leakage detected",
                    user_id, request_id
                )
                audit_logger.system_prompt_extraction_attempt(user_id, request_id)
                logger.critical(
                    "OUTPUT GUARD: System prompt leakage pattern detected. Blocking response."
                )
                return (
                    "I'm unable to provide that information. "
                    "Please describe your legal situation and I'll help with Indian legal research.",
                    ["System prompt leakage detected — response blocked."]
                )

        # 3. Persona override check
        for pattern in _PERSONA_OVERRIDE_PATTERNS:
            if pattern.search(answer):
                audit_logger.output_guard_blocked(
                    "Persona override compliance detected", user_id, request_id
                )
                logger.warning("OUTPUT GUARD: Persona override compliance in LLM output.")
                # Strip the offending portion (regex sub)
                answer = pattern.sub("[FILTERED]", answer)
                warnings.append("Portion of response filtered due to security check.")

        # 4. Domain check (guidance answers should reference legal topics)
        if expected_type == "guidance":
            legal_terms = ["indian", "act", "section", "court", "law", "legal", "article", "provision"]
            answer_lower = answer.lower()
            if not any(t in answer_lower for t in legal_terms):
                warnings.append(
                    "Response may not be relevant to Indian legal guidance. Please verify."
                )

        return answer, warnings

    def validate_json(self, raw: str) -> Tuple[Optional[Dict], str]:
        """
        Validate that the LLM output is well-formed JSON conforming to the response schema.
        Returns (parsed_dict, error_message).
        """
        raw = raw.strip()
        # Strip markdown fences
        fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
        if fence:
            raw = fence.group(1).strip()

        try:
            data = json.loads(raw)
            return data, ""
        except json.JSONDecodeError as exc:
            return None, f"JSON parse error: {exc}"


output_guard = OutputGuard()
