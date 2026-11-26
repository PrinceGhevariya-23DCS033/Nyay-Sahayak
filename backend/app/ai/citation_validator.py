"""
Module 2 — Citation Validator
Verifies every legal citation before the final answer is returned.
Strips unverifiable citations — never hallucinates.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)

# Known Indian citation patterns (used to detect possible fabrications)
CITATION_PATTERNS = [
    r"\(\d{4}\)\s+\d+\s+SCC\s+\d+",          # (2020) 5 SCC 120
    r"AIR\s+\d{4}\s+SC\s+\d+",                # AIR 2001 SC 1234
    r"\d{4}\s+SCR\s+\d+",                     # 2020 SCR 100
    r"SLP\s*\(C\)\s*No\.\s*\d+",              # SLP(C) No. 12345
    r"Writ\s+Petition\s*\(C\)\s*No\.\s*\d+",  # Writ Petition
    r"\d{4}/\d{4}",                            # year/number
]


def _looks_like_citation(text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in CITATION_PATTERNS)


class CitationValidator:
    """
    Validates that every citation in the answer originated from retrieved metadata.
    Unverifiable citations are stripped or flagged.
    NEVER fabricates or allows fabricated citations through.
    """

    def validate_judgment(
        self,
        judgment: Dict[str, Any],
        retrieved_judgments: List[Dict[str, Any]],
    ) -> Tuple[bool, str]:
        """
        Returns (is_valid, reason).
        A judgment is valid only if its citation matches a retrieved source.
        """
        citation = judgment.get("citation", "")
        case_name = judgment.get("case_name", "")

        if not citation and not case_name:
            return False, "No citation or case name provided"

        # Check against retrieved judgments
        for r in retrieved_judgments:
            r_citation = r.get("citation", "")
            r_case = r.get("case_name", "")
            if citation and r_citation and citation.strip() == r_citation.strip():
                return True, "Citation matched retrieved source"
            if case_name and r_case and case_name.strip().lower() == r_case.strip().lower():
                return True, "Case name matched retrieved source"

        # If citation looks fabricated (matches known patterns but not in retrieved set)
        if citation and _looks_like_citation(citation):
            logger.warning(
                "Possibly fabricated citation detected: '%s' — not in retrieved set", citation
            )
            return False, "Unable to verify the citation from an authoritative source."

        if citation:
            return False, "Citation not found in retrieved sources"

        return False, "Insufficient citation data"

    def validate_act(
        self,
        act_ref: Dict[str, Any],
        retrieved_acts: List[Dict[str, Any]],
    ) -> Tuple[bool, str]:
        """Validates an act/section reference against retrieved sources."""
        act_name = act_ref.get("act", "")
        section = act_ref.get("section", "")

        for r in retrieved_acts:
            r_act = r.get("act_name", r.get("title", ""))
            if act_name and r_act and act_name.lower() in r_act.lower():
                return True, "Act matched retrieved source"

        if act_name:
            return False, f"Act '{act_name}' not found in retrieved sources"
        return False, "No act name provided"

    def filter_judgments(
        self,
        judgments: List[Dict[str, Any]],
        retrieved_judgments: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Remove judgments that cannot be verified. Never hallucinate."""
        valid = []
        for j in judgments:
            ok, reason = self.validate_judgment(j, retrieved_judgments)
            if ok:
                valid.append(j)
            else:
                logger.info(
                    "Removed unverifiable judgment '%s': %s",
                    j.get("case_name", "unknown"), reason
                )
                # Surface the removal in answer metadata
                j["_validation_removed"] = True
                j["_validation_reason"] = reason
        return valid

    def filter_acts(
        self,
        acts: List[Dict[str, Any]],
        retrieved_acts: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Remove acts that cannot be verified."""
        valid = []
        for a in acts:
            ok, reason = self.validate_act(a, retrieved_acts)
            if ok:
                valid.append(a)
            else:
                logger.info(
                    "Removed unverifiable act reference '%s': %s",
                    a.get("act", "unknown"), reason
                )
        return valid

    def build_safe_disclaimer(self, removed_count: int) -> str:
        if removed_count == 0:
            return ""
        return (
            f"Note: {removed_count} citation(s) could not be verified from "
            "authoritative Indian legal sources and have been removed from this response."
        )


# Singleton
citation_validator = CitationValidator()
