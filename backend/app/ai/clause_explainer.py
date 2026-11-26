
import json
import re
from typing import List, Dict, Any
from langchain_core.messages import SystemMessage, HumanMessage
from app.ai.llm_router import llm_router

SYSTEM_PROMPT = (
    "You are a legal assistant analyzing Indian legal documents. "
    "For each clause provided, respond with a JSON array of objects. "
    "Each object must have exactly: explanation (plain English, 1-2 sentences), "
    "risk_level (HIGH/MEDIUM/LOW), why_it_matters (one sentence), "
    "negotiation_suggestion (one sentence), confidence (0.0-1.0). "
    "Be concise and specific. Respond with JSON array only, no markdown."
)


def explain_clauses_batch(clauses: List[Dict], document_type: str) -> List[Dict[str, Any]]:
    if not clauses:
        return []

    # Build compact batch text — shorter per clause to reduce token count
    parts = []
    for i, c in enumerate(clauses):
        parts.append(f"[{i+1}] {c['heading']}: {c['clause_text'][:400]}")
    batch_text = "\n".join(parts)

    # Skip RAG retrieval during batch processing — it adds latency without much benefit
    # for flagged clauses (they're already identified by rule engine)
    user_msg = (
        f"Document type: {document_type}\n\n"
        f"Analyze these {len(clauses)} clauses:\n{batch_text}\n\n"
        f"Respond with a JSON array of {len(clauses)} objects."
    )

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_msg)
    ]

    # Tokens per clause: ~150 output tokens × num clauses
    output_tokens = min(150 * len(clauses) + 100, 1200)
    result = llm_router.invoke(messages, task_type="clause_explanation", max_tokens=output_tokens, temperature=0.1)
    content = result.get("content", "")

    explanations = _parse_json_array(content)
    if not explanations:
        explanations = [_stub_exp() for _ in clauses]

    outputs = []
    for c, exp in zip(clauses, explanations):
        outputs.append({
            "clause_id": c["clause_id"],
            "explanation": exp.get("explanation", ""),
            "risk_level": exp.get("risk_level", "MEDIUM"),
            "why_it_matters": exp.get("why_it_matters", ""),
            "negotiation_suggestion": exp.get("negotiation_suggestion", ""),
            "confidence": float(exp.get("confidence", 0.5)),
            "legal_refs": [],  # RAG refs skipped for speed; available via chat endpoint
            "generation_status": "failed" if not exp.get("explanation") else "success",
            "model_used": result.get("model", "unknown"),
            "cached": result.get("cached", False)
        })
    return outputs


def _parse_json_array(text: str) -> List[dict]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```json?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    # Try full parse
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "clauses" in data:
            return data["clauses"]
    except Exception:
        pass
    # Try to extract first valid JSON array
    match = re.search(r'\[.*\]', text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _stub_exp() -> dict:
    return {
        "explanation": "[Generation failed - manual review needed]",
        "risk_level": "MEDIUM",
        "why_it_matters": "",
        "negotiation_suggestion": "",
        "confidence": 0.0
    }
