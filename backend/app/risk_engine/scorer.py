import json
import re
import logging
from typing import List, Dict, Any
from langchain_core.messages import SystemMessage, HumanMessage
from app.ai.llm_router import llm_router

logger = logging.getLogger(__name__)

SEVERITY_WEIGHTS = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}

SYSTEM_PROMPT = (
    "You are an expert legal risk analyst evaluating a contract or legal document. "
    "Given document info, detected rule triggers, and clause summaries, perform a deep legal risk evaluation. "
    "Respond with a JSON object containing: "
    "risk_score (integer between 0 and 100), "
    "risk_level ('HIGH', 'MEDIUM', or 'LOW'), "
    "overall_risk_explanation (a detailed 3-5 sentence explanation detailing the core legal exposures, liability dangers, unilateral rights, and financial risks), "
    "key_risk_drivers (array of objects with 'category', 'severity' ('HIGH'/'MEDIUM'/'LOW'), and 'explanation'), "
    "mitigation_recommendations (array of 3-5 actionable negotiation suggestions). "
    "Be specific and legally sound. Respond with JSON only, no markdown formatting outside JSON."
)


def calculate_risk_score(
    rule_flags: List[Dict],
    explanations: List[Dict],
    document_type: str = "Unknown",
    clauses: List[Dict] = None
) -> Dict[str, Any]:
    """
    Computes document risk score and uses LLM for deep risk analysis & explanations.
    """
    # 1. Rule-based baseline score
    base_score = 0
    seen = set()
    for f in rule_flags:
        key = f.get("clause_id", "") + f.get("rule_id", "")
        if key in seen:
            continue
        seen.add(key)
        base_score += SEVERITY_WEIGHTS.get(f.get("severity", "LOW"), 1) * 12

    base_score = min(base_score, 90)

    # 2. Build context for LLM risk explanation
    flag_summary = "\n".join([
        f"- [{f.get('severity', 'MED')}] {f.get('category')}: Triggered by '{f.get('trigger_text')}'"
        for f in rule_flags[:10]
    ]) or "No static rule triggers."

    exp_summary = "\n".join([
        f"- Clause {e.get('clause_id')}: {e.get('explanation')} (Risk: {e.get('risk_level')})"
        for e in explanations[:8]
    ]) or "No individual clause explanations available."

    clause_sample = ""
    if clauses:
        clause_sample = "\n".join([f"- {c.get('heading', 'Clause')}: {c.get('clause_text', '')[:150]}" for c in clauses[:6]])

    user_msg = (
        f"Document Type: {document_type}\n"
        f"Rule Flags:\n{flag_summary}\n\n"
        f"Clause Explanations:\n{exp_summary}\n\n"
        f"Key Clauses:\n{clause_sample}\n\n"
        f"Baseline Rule Score: {base_score}/100.\n"
        f"Provide a comprehensive LLM risk analysis and detailed explanation. Respond with JSON only."
    )

    try:
        messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_msg)]
        result = llm_router.invoke(messages, task_type="clause_explanation", max_tokens=700, temperature=0.2)
        content = result.get("content", "")

        content = re.sub(r"^```json?\s*", "", content.strip())
        content = re.sub(r"\s*```$", "", content)
        data = json.loads(content)

        if isinstance(data, dict) and "overall_risk_explanation" in data:
            llm_score = data.get("risk_score", base_score)
            # Combine baseline rule score with LLM score if present
            final_score = max(base_score, int(llm_score)) if llm_score is not None else base_score
            final_score = min(max(final_score, 10), 100)

            return {
                "risk_score": final_score,
                "risk_level": data.get("risk_level", "HIGH" if final_score > 60 else "MEDIUM" if final_score > 30 else "LOW"),
                "overall_risk_explanation": data.get("overall_risk_explanation", ""),
                "key_risk_drivers": data.get("key_risk_drivers", []),
                "mitigation_recommendations": data.get("mitigation_recommendations", []),
                "model_used": result.get("model", "unknown")
            }
    except Exception as e:
        logger.warning(f"LLM risk explanation generation failed: {e}")

    # Fallback if LLM call fails
    risk_lvl = "HIGH" if base_score > 60 else "MEDIUM" if base_score > 30 else "LOW"
    default_exp = (
        f"This document presents a {risk_lvl.lower()} risk profile based on flagged terms. "
        f"Key areas of concern include {', '.join(set([f.get('category', '') for f in rule_flags if f.get('category')])) or 'standard contractual obligations'}."
    )

    return {
        "risk_score": base_score,
        "risk_level": risk_lvl,
        "overall_risk_explanation": default_exp,
        "key_risk_drivers": [{"category": f.get("category", "General"), "severity": f.get("severity", "MEDIUM"), "explanation": f.get("trigger_text", "")} for f in rule_flags[:5]],
        "mitigation_recommendations": ["Review indemnity and liability limitation clauses.", "Seek legal counsel for unilateral termination terms."],
        "model_used": "rule_fallback"
    }