"""
Module 2 — Legal Source Router
Dynamically determines which legal source providers to query
based on the research plan. Never returns hardcoded "if rent → Rent Act" mappings.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Source type constants
# ---------------------------------------------------------------------------

class LegalSourceType(str, Enum):
    ACT = "ACT"
    SECTION = "SECTION"
    ARTICLE = "ARTICLE"
    RULE = "RULE"
    REGULATION = "REGULATION"
    NOTIFICATION = "NOTIFICATION"
    CIRCULAR = "CIRCULAR"
    CONSTITUTION = "CONSTITUTION"
    SUPREME_COURT_JUDGMENT = "SUPREME_COURT_JUDGMENT"
    HIGH_COURT_JUDGMENT = "HIGH_COURT_JUDGMENT"
    COURT_ORDER = "COURT_ORDER"
    CASE = "CASE"
    PROCEDURE = "PROCEDURE"
    GOVERNMENT_SOURCE = "GOVERNMENT_SOURCE"


@dataclass
class SourceQuery:
    source_type: LegalSourceType
    provider: str                        # which adapter to use
    query: str
    filters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 1                    # lower = higher priority


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

class LegalSourceRouter:
    """
    Maps a research plan to a list of SourceQuery objects.
    Selection is based on what the plan requests — not on hardcoded domain rules.
    """

    def route(self, plan: Dict[str, Any]) -> List[SourceQuery]:
        queries: List[SourceQuery] = []

        jurisdiction = plan.get("jurisdiction", {})
        state = jurisdiction.get("state")

        # --- Act/Section queries → India Code ---
        for q in plan.get("act_queries", []):
            queries.append(SourceQuery(
                source_type=LegalSourceType.ACT,
                provider="indiacode_ecourts",
                query=q,
                filters={"jurisdiction": "India", "state": state},
                priority=1,
            ))

        for q in plan.get("section_queries", []):
            queries.append(SourceQuery(
                source_type=LegalSourceType.SECTION,
                provider="indiacode_ecourts",
                query=q,
                filters={"jurisdiction": "India", "state": state},
                priority=1,
            ))

        # --- Constitutional queries → India Code / Constitution ---
        for q in plan.get("constitutional_queries", []):
            queries.append(SourceQuery(
                source_type=LegalSourceType.CONSTITUTION,
                provider="indiacode_ecourts",
                query=q,
                filters={"jurisdiction": "India"},
                priority=2,
            ))

        # --- Judgment queries → IndiaCode eCourtsIndia ---
        for q in plan.get("judgment_queries", []):
            queries.append(SourceQuery(
                source_type=LegalSourceType.CASE,
                provider="indiacode_ecourts",
                query=q,
                filters={"state": state},
                priority=2,
            ))

        # --- Procedure queries → IndiaCode instruments and rules ---
        for q in plan.get("procedure_queries", []):
            queries.append(SourceQuery(
                source_type=LegalSourceType.PROCEDURE,
                provider="indiacode_ecourts",
                query=q,
                filters={"jurisdiction": "India"},
                priority=3,
            ))

        # Sort by priority (ascending = execute high-priority first)
        queries.sort(key=lambda x: x.priority)

        logger.info(
            "Source router produced %d queries for plan with domains=%s",
            len(queries), plan.get("potential_legal_domains", [])
        )
        return queries

    def deduplicate(self, queries: List[SourceQuery]) -> List[SourceQuery]:
        """Remove near-duplicate queries (same provider + type + similar query)."""
        seen = set()
        unique = []
        for q in queries:
            key = (q.provider, q.source_type, q.query[:80].lower())
            if key not in seen:
                seen.add(key)
                unique.append(q)
        return unique


# Singleton
legal_source_router = LegalSourceRouter()
