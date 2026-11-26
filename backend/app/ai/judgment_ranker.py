"""
Module 2 — Judgment Ranker
Multi-factor relevance scoring for Indian court judgments.
All weights are configurable via env, never hardcoded in logic.
"""
from __future__ import annotations

import logging
import math
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Court authority levels (higher = more authoritative)
COURT_AUTHORITY = {
    "supreme court of india": 1.0,
    "supreme court": 1.0,
    "high court": 0.7,
    "district court": 0.4,
    "tribunal": 0.3,
    "other": 0.2,
}


def _court_score(court: str) -> float:
    if not court:
        return 0.2
    court_lower = court.lower()
    for name, score in COURT_AUTHORITY.items():
        if name in court_lower:
            return score
    return 0.2


def _recency_score(date_str: Optional[str]) -> float:
    """More recent = higher score. Exponential decay over ~10 years."""
    if not date_str:
        return 0.3
    try:
        # Try common formats
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y"):
            try:
                dt = datetime.strptime(date_str.strip()[:10], fmt)
                break
            except ValueError:
                continue
        else:
            return 0.3

        now = datetime.now()
        days_old = max(0, (now - dt).days)
        # half-life ~5 years (1825 days)
        return math.exp(-days_old / 1825)
    except Exception:
        return 0.3


def _jurisdiction_match(judgment_state: Optional[str], query_state: Optional[str]) -> float:
    if not query_state:
        return 0.5  # neutral when jurisdiction not specified
    if not judgment_state:
        return 0.3
    if judgment_state.lower() == query_state.lower():
        return 1.0
    return 0.2


def _statutory_match(judgment_acts: List[str], query_acts: List[str]) -> float:
    if not query_acts or not judgment_acts:
        return 0.0
    j_lower = {a.lower() for a in judgment_acts}
    q_lower = {a.lower() for a in query_acts}
    overlap = j_lower & q_lower
    if not q_lower:
        return 0.0
    return len(overlap) / len(q_lower)


class JudgmentRanker:
    """
    Scores judgments using configurable multi-factor weighting.
    Weights read from settings — never hardcoded here.
    """

    @property
    def weights(self) -> Dict[str, float]:
        return {
            "semantic": settings.RANKING_WEIGHT_SEMANTIC,
            "legal_issue": settings.RANKING_WEIGHT_LEGAL_ISSUE,
            "fact": settings.RANKING_WEIGHT_FACT,
            "authority": settings.RANKING_WEIGHT_AUTHORITY,
            "jurisdiction": settings.RANKING_WEIGHT_JURISDICTION,
            "recency": settings.RANKING_WEIGHT_RECENCY,
            "statutory": settings.RANKING_WEIGHT_STATUTORY,
        }

    def score(
        self,
        judgment: Dict[str, Any],
        query_context: Dict[str, Any],
        semantic_score: float = 0.5,
    ) -> float:
        """
        Compute composite relevance score for a judgment.

        judgment keys: case_name, court, date, citation, legal_provisions, state, legal_issue
        query_context keys: legal_issue, acts, state, situation
        """
        w = self.weights

        authority = _court_score(judgment.get("court", ""))
        recency = _recency_score(judgment.get("date"))
        jurisdiction = _jurisdiction_match(
            judgment.get("state"), query_context.get("state")
        )
        statutory = _statutory_match(
            judgment.get("legal_provisions", []),
            query_context.get("acts", []),
        )

        # Keyword overlap is a deterministic fallback when embeddings are absent.
        j_issue = judgment.get("legal_issue", "").lower()
        q_issue = query_context.get("legal_issue", "").lower()
        if j_issue and q_issue:
            j_words = set(re.findall(r"\w+", j_issue))
            q_words = set(re.findall(r"\w+", q_issue))
            legal_issue_score = len(j_words & q_words) / max(len(q_words), 1)
        else:
            legal_issue_score = 0.3

        query_text = " ".join([
            str(query_context.get("situation", "")),
            str(query_context.get("legal_issue", "")),
        ]).lower()
        fact_text = " ".join([
            str(judgment.get("facts_summary", "")),
            str(judgment.get("why_relevant", "")),
            str(judgment.get("legal_issue", "")),
        ]).lower()
        query_words = set(re.findall(r"\w+", query_text))
        fact_words = set(re.findall(r"\w+", fact_text))
        fact_similarity = len(query_words & fact_words) / max(len(query_words), 1)

        score = (
            w["semantic"] * semantic_score
            + w["legal_issue"] * legal_issue_score
            + w["fact"] * fact_similarity
            + w["authority"] * authority
            + w["jurisdiction"] * jurisdiction
            + w["recency"] * recency
            + w["statutory"] * statutory
        )

        judgment["relevance_score"] = round(score, 4)
        judgment["_score_breakdown"] = {
            "semantic": round(semantic_score, 3),
            "legal_issue": round(legal_issue_score, 3),
            "fact": round(fact_similarity, 3),
            "authority": round(authority, 3),
            "jurisdiction": round(jurisdiction, 3),
            "recency": round(recency, 3),
            "statutory": round(statutory, 3),
        }
        return score

    def rank(
        self,
        judgments: List[Dict[str, Any]],
        query_context: Dict[str, Any],
        semantic_scores: Optional[Dict[str, float]] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Rank a list of judgments and return top_k.
        semantic_scores: optional map of citation → float from embedding retrieval.
        """
        for j in judgments:
            citation = j.get("citation", "")
            sem = (semantic_scores or {}).get(citation, 0.5)
            self.score(j, query_context, sem)

        ranked = sorted(judgments, key=lambda x: x.get("relevance_score", 0), reverse=True)
        return ranked[:top_k]


# Singleton
judgment_ranker = JudgmentRanker()
