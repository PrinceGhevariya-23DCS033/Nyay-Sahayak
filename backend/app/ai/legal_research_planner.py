"""
Module 2 — Legal Research Planner
Dynamically generates a research plan from a user's legal situation.
Uses FAST_MODEL. Research loop capped at MAX_RESEARCH_ITERATIONS.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

from langchain_core.messages import SystemMessage, HumanMessage

from app.ai.models.model_router import model_router
from app.core.config import get_settings
from app.ai.situation_analyzer import situation_analyzer

settings = get_settings()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt for the planner
# ---------------------------------------------------------------------------

QUERY_SYSTEM = """You are an Indian legal research planner.
Your task is to analyze the user's situation and extract key information, as well as generate highly specific search queries for retrieving Indian laws and judgments.
Do NOT hardcode generic mappings. Dynamically understand the facts.
You must output ONLY a valid JSON object with the exact keys below.

{
  "important_facts": ["fact 1", "fact 2"],
  "parties_involved": ["party 1", "party 2"],
  "transaction_event": ["event 1"],
  "requested_outcome": "what the user wants",
  "legal_issues": ["issue 1", "issue 2"],
  "jurisdiction_state": "state name if mentioned, else null",
  "important_dates_amounts": ["date 1", "amount 1"],
  "evidence_mentioned": ["evidence 1"],
  "legal_concepts_to_research": ["concept 1"],
  "act_queries": ["query 1", "query 2"],
  "judgment_queries": ["query 1", "query 2"],
  "rule_queries": ["query 1", "query 2"],
  "procedure_queries": ["query 1", "query 2"]
}

Rules for queries:
- Generate 2 to 3 queries per category (no more — combine similar searches).
- Queries must be short (3 to 8 words) consisting of legal concepts (e.g. "online purchase non delivery consumer compensation").
- Do NOT include full sentences. Do NOT include personal names or specific amounts in queries.
- Do NOT generate nearly identical queries — prefer one broad high-quality search over multiple redundant ones.
- Only generate queries for categories that are relevant to the actual legal problem.
- Output ONLY the JSON object, with no markdown formatting or extra text.
"""

def _parse_planner_response(raw: str) -> Dict[str, Any]:
    """
    Robustly extract a JSON object from the LLM response.
    Handles:
      - Plain JSON
      - ```json ... ``` fences
      - Reasoning preamble before the JSON (common with openrouter/free)
      - JSON embedded inside prose
    """
    import json, re
    raw = raw.strip()

    # Strategy 1: try the entire response as-is
    try:
        v = json.loads(raw)
        if isinstance(v, dict) and any(k in v for k in ("act_queries", "judgment_queries", "legal_questions", "important_facts")):
            return v
    except json.JSONDecodeError:
        pass

    # Strategy 2: extract from markdown code fence ```json ... ``` or ``` ... ```
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if fence_match:
        try:
            v = json.loads(fence_match.group(1).strip())
            if isinstance(v, dict):
                return v
        except json.JSONDecodeError:
            pass

    # Strategy 3: Greedily expand from the first '{' to the last '}'
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        candidate = raw[start : end + 1]
        try:
            v = json.loads(candidate)
            if isinstance(v, dict):
                return v
        except json.JSONDecodeError:
            pass

    # Strategy 4: Find all balanced outer {...} candidates
    candidates = []
    stack = []
    start_idx = None
    for i, char in enumerate(raw):
        if char == "{":
            if not stack:
                start_idx = i
            stack.append("{")
        elif char == "}" and stack:
            stack.pop()
            if not stack and start_idx is not None:
                candidates.append(raw[start_idx : i + 1])

    best: Dict[str, Any] = {}
    for cand in candidates:
        try:
            v = json.loads(cand)
            if isinstance(v, dict) and len(v) > len(best):
                best = v
        except json.JSONDecodeError:
            pass

    if not best:
        logger.warning("Unified planner JSON parse failed. Raw (first 300 chars): %s", raw[:300])
    return best

def _empty_plan() -> Dict[str, Any]:
    return {
        "important_facts": [],
        "parties_involved": [],
        "transaction_event": [],
        "requested_outcome": "",
        "legal_issues": [],
        "jurisdiction_state": None,
        "important_dates_amounts": [],
        "evidence_mentioned": [],
        "legal_concepts_to_research": [],
        "act_queries": [],
        "judgment_queries": [],
        "rule_queries": [],
        "procedure_queries": [],
        "legal_questions": [],
        "facts_to_clarify": [],
        "jurisdiction": {"country": "India", "state": None, "city": None},
        "potential_legal_domains": [],
        "language": "en",
    }


def _deterministic_queries(situation: str, facts: Dict[str, Any], language: str) -> Dict[str, Any]:
    """Build short legal-concept queries when OpenRouter is unavailable."""
    issues = facts.get("legal_problem_candidates", [])
    query_pool = []
    if "online purchase" in issues:
        query_pool.extend([
            "online purchase non delivery",
            "consumer refund compensation",
            "deficiency service online seller",
            "non delivery consumer judgment",
        ])
    if "security deposit" in issues:
        query_pool.extend([
            "tenant security deposit refund",
            "landlord deposit deduction repairs",
            "security deposit consumer remedy",
        ])
    query_pool.extend([
        "consumer complaint refund remedy",
        "contract breach compensation judgment",
    ])
    queries = []
    for query in query_pool:
        if 3 <= len(query.split()) <= 10 and query not in queries:
            queries.append(query)
    queries = queries[:5]
    state = facts.get("state")
    questions = [
        "Which Indian law may apply?",
        "What refund or compensation remedies exist?",
        "What evidence and procedure are relevant?",
    ]
    plan = _empty_plan()
    plan.update({
        "legal_questions": questions,
        "facts_to_clarify": facts.get("missing_facts", []),
        "jurisdiction": {"country": "India", "state": state, "city": facts.get("city")},
        "potential_legal_domains": facts.get("legal_problem_candidates", []),
        "act_queries": queries,
        "judgment_queries": queries,
        "procedure_queries": queries[:2],
        "language": language,
        "facts": facts,
        "situation": situation,
        "_deterministic": True,
    })
    return plan


# ---------------------------------------------------------------------------
# Main planner
# ---------------------------------------------------------------------------

class LegalResearchPlanner:
    """
    Turns a free-text user situation into a structured research plan.
    Iterative refinement up to MAX_RESEARCH_ITERATIONS.
    """

    def plan(
        self,
        user_situation: str,
        state: Optional[str] = None,
        language: str = "en",
        previous_plan: Optional[Dict] = None,
        iteration: int = 1,
        facts: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:

        if iteration > settings.MAX_RESEARCH_ITERATIONS:
            logger.warning("Research planner hit iteration cap (%d)", settings.MAX_RESEARCH_ITERATIONS)
            return previous_plan or _empty_plan()

        facts = facts or situation_analyzer.analyze(user_situation, state=state)
        fallback = _deterministic_queries(user_situation, facts, language)

        logger.info("[LLM] query_generation provider=openrouter/free")

        result = model_router.invoke(
            messages=[
                SystemMessage(content=QUERY_SYSTEM),
                HumanMessage(content=user_situation),
            ],
            task_type="routing",
        )

        if result.get("error") or not result.get("content"):
            logger.error("Planner LLM call failed: %s", result.get("error"))
            fallback_plan = previous_plan or fallback
            fallback_plan["_llm_error"] = result.get("error", "planner provider failure")
            logger.info("[LLM] deterministic fallback -> short queries %s", fallback_plan["act_queries"])
            return fallback_plan

        parsed_plan = _parse_planner_response(result["content"])
        if not parsed_plan:
            parsed_plan = fallback
        
        plan = _empty_plan()
        plan.update(parsed_plan)
        plan["facts"] = parsed_plan
        plan["situation"] = user_situation
        plan["language"] = language
        plan["_iteration"] = iteration
        plan["_model"] = result.get("model")

        # Required traces
        logger.info("[RESEARCH] facts=%s issues=%s jurisdiction=%s", 
                    plan.get("important_facts"), plan.get("legal_issues"), plan.get("jurisdiction_state"))
        logger.info("[QUERIES] acts=%s judgments=%s rules=%s procedure=%s", 
                    plan.get("act_queries"), plan.get("judgment_queries"), plan.get("rule_queries"), plan.get("procedure_queries"))

        # If jurisdiction was explicitly provided by user, override
        final_state = state or plan.get("jurisdiction_state")
        plan["jurisdiction"] = {"country": "India", "state": final_state, "city": None}
        plan["jurisdiction_state"] = final_state

        logger.info(
            "Research plan generated (iter=%d)",
            iteration
        )
        return plan

    def needs_refinement(self, plan: Dict, retrieved_count: int) -> bool:
        """True if retrieval was poor and refinement may help."""
        return (
            retrieved_count == 0
            and bool(plan.get("act_queries") or plan.get("judgment_queries"))
            and plan.get("_iteration", 1) < settings.MAX_RESEARCH_ITERATIONS
        )


# Singleton
legal_research_planner = LegalResearchPlanner()
