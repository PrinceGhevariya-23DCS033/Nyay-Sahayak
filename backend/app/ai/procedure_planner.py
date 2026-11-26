"""Evidence-bound, situation-specific procedural guidance."""
from __future__ import annotations

from typing import Any, Dict, List


class ProcedurePlanner:
    def plan(
        self,
        facts: Dict[str, Any],
        jurisdiction: Dict[str, Any],
        legal_issues: List[str],
        retrieved_law: List[Dict[str, Any]],
        retrieved_procedure: List[Dict[str, Any]],
        user_goal: str,
    ) -> Dict[str, Any]:
        source_ids = [
            item.get("source_id") or item.get("url")
            for item in [*retrieved_law, *retrieved_procedure]
            if item.get("source_id") or item.get("url")
        ]
        steps = []
        if facts.get("documents"):
            steps.append({"step": 1, "action": "Check the agreement for refund, deduction, damage, and notice terms.", "reason": "The written terms may define the parties' obligations.", "source_ids": source_ids[:2]})
        steps.append({"step": len(steps) + 1, "action": "Preserve payment proof, communications, photographs, receipts, and move-out records.", "reason": "These records connect the disputed facts to the legal issue.", "source_ids": source_ids[:2]})
        if facts.get("amounts"):
            steps.append({"step": len(steps) + 1, "action": "Send a written, itemised demand for the disputed amount and supporting documents for any deduction.", "reason": "It records the requested remedy and gives the other party an opportunity to respond.", "source_ids": source_ids[:2]})
        if source_ids:
            steps.append({"step": len(steps) + 1, "action": "Compare the response with the retrieved law and identify the forum or remedy expressly supported by those sources.", "reason": "The correct forum depends on the verified legal framework and facts.", "source_ids": source_ids[:4]})
        else:
            steps.append({"step": len(steps) + 1, "action": "Obtain current state-specific legal research before choosing a formal forum or filing.", "reason": "No authoritative procedural source was retrieved.", "source_ids": []})
        return {
            "steps": steps,
            "documents_required": facts.get("documents", []),
            "evidence_required": ["payment proof", "written communications", "photographs or inspection records"],
            "possible_forums": ["To be determined from verified state-specific procedure"],
            "deadlines": [],
            "warnings": ["Do not choose a forum or limitation period without verifying the current applicable procedure."],
        }


procedure_planner = ProcedurePlanner()