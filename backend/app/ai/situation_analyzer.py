"""Deterministic extraction of facts needed to drive Indian legal research."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


_STATE_NAMES = (
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Delhi",
)


def _unique(values: List[str]) -> List[str]:
    result = []
    seen = set()
    for value in values:
        key = value.lower().strip()
        if key and key not in seen:
            seen.add(key)
            result.append(value.strip())
    return result


class SituationAnalyzer:
    """Extracts research-driving facts without deciding the applicable law."""

    def analyze(self, situation: str, state: Optional[str] = None) -> Dict[str, Any]:
        text = situation.strip()
        lower = text.lower()
        states = [name for name in _STATE_NAMES if name.lower() in lower]
        resolved_state = state or (states[0] if states else None)
        city = None
        city_match = re.search(r"\bin\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", text)
        if city_match and city_match.group(1).lower() not in {s.lower() for s in _STATE_NAMES}:
            city = city_match.group(1)

        amounts = re.findall(r"(?:\u20b9|INR\s*)[\s\d,]+(?:\.\d+)?", text, re.I)
        dates = re.findall(r"\b\d+\s+(?:days?|months?|years?)\b", lower)
        people = []
        relationships = []
        events = []
        documents = []
        candidates = []
        facts = []

        if "landlord" in lower or "tenant" in lower or "rented" in lower or "rent" in lower:
            relationships.append("tenant-landlord")
            candidates.extend(["tenancy", "security deposit", "rent/property dispute"])
        if "deposit" in lower:
            events.append("security deposit withheld or disputed")
            facts.append("security deposit dispute")
        if "agreement" in lower or "lease" in lower or "contract" in lower:
            documents.append("rental/contract agreement")
            facts.append("written agreement mentioned")
        if "painting" in lower or "repair" in lower or "damage" in lower:
            events.append("deduction claimed for repair or painting")
            candidates.append("permissible deductions and damages")
        if "employer" in lower or "salary" in lower or "wages" in lower or "paid me" in lower:
            relationships.append("employee-employer")
            candidates.extend(["employment", "unpaid wages or salary"])
        if "eviction" in lower or "notice" in lower:
            events.append("notice or threatened termination/eviction")
            candidates.append("notice validity and procedure")
        if "builder" in lower or "possession" in lower or "flat" in lower:
            relationships.append("homebuyer-builder")
            candidates.extend(["real estate possession", "consumer/property remedy"])
        if any(term in lower for term in ("online", "website", "e-commerce", "ordered", "seller")):
            relationships.append("consumer-seller")
            candidates.extend(["online purchase", "consumer refund", "deficiency in service"])
            if "delivery" in lower or "arrived" in lower:
                events.append("online order not delivered")
            if "refund" in lower or "paid" in lower:
                events.append("consumer payment not refunded")
        if "join another company" in lower or "restraint" in lower or "cannot join" in lower:
            candidates.append("contractual restraint on employment")

        if "moved out" in lower or "ended" in lower:
            events.append("tenancy or contract ended")
        if "what can i do" in lower or "recover" in lower or "get back" in lower:
            user_goal = "recover the disputed amount or obtain a practical remedy"
        elif "notice" in lower:
            user_goal = "understand and respond to the notice"
        elif "file" in lower:
            user_goal = "identify an appropriate filing or procedure"
        else:
            user_goal = "understand the applicable law and next steps"

        facts.extend(_unique(events))
        facts.extend(_unique(amounts))
        facts.extend(_unique(dates))
        missing = []
        if not resolved_state:
            missing.append("state or Union Territory")
        if "deposit" in lower:
            for phrase, question in (
                ("agreement", "Does the agreement specify deductions or inspection requirements?"),
                ("proof", "Do you have proof of the deposit payment?"),
                ("notice", "Have you sent a written demand for the refund?"),
            ):
                if phrase not in lower:
                    missing.append(question)
        if "landlord" in lower and "rent" not in lower:
            missing.append("Was rent and any agreed utility amount fully paid?")

        return {
            "facts": _unique(facts),
            "people": people,
            "relationships": _unique(relationships),
            "location": {"state": resolved_state, "city": city, "country": "India"},
            "state": resolved_state,
            "city": city,
            "dates": _unique(dates),
            "amounts": _unique(amounts),
            "documents": _unique(documents),
            "events": _unique(events),
            "user_goal": user_goal,
            "legal_problem_candidates": _unique(candidates),
            "missing_facts": _unique(missing),
        }

    def research_queries(self, situation: str, facts: Dict[str, Any]) -> List[str]:
        """Build fact + issue + jurisdiction queries for source adapters."""
        state = facts.get("state") or "India"
        issues = " ".join(facts.get("legal_problem_candidates", [])) or situation
        queries = [
            f"{issues} {state} applicable law",
            f"{issues} {state} judgment",
            f"{issues} {state} procedure remedy",
        ]
        if "security deposit" in " ".join(facts.get("facts", [])).lower():
            queries.extend([
                f"security deposit tenant landlord refund {state}",
                f"tenant security deposit deduction repairs {state}",
                "landlord withholding security deposit painting India judgment",
            ])
        return _unique(queries)


situation_analyzer = SituationAnalyzer()