
import json
import re
from typing import Dict, Any
from langchain_core.messages import SystemMessage, HumanMessage
from app.ai.llm_router import llm_router

SYSTEM_PROMPT = (
    "You are an expert legal summarizer. Given a legal document text and its key clauses, produce a single, comprehensive, detailed legal summary. "
    "Respond with a JSON object containing: "
    "detailed_summary (a thorough, well-structured, multi-paragraph analysis explaining the document type, core purpose, party obligations, key rights, financial/termination terms, and overall impact), "
    "key_takeaways (a list of 3-5 crucial bullet point insights), "
    "eli5 (a 1-2 sentence simple plain-English explanation for non-lawyers). "
    "Provide high detail. Respond with JSON only, no markdown formatting outside JSON."
)


def summarize_document(full_text: str, clauses: list, document_type: str) -> Dict[str, Any]:
    sample = full_text[:3000]

    clause_lines = [
        f"- {c['heading']}: {c['clause_text'][:200]}"
        for c in clauses[:8]
    ]
    clause_summary = "\n".join(clause_lines)

    user_msg = (
        f"Document type: {document_type}\n\n"
        f"Document excerpt:\n{sample}\n\n"
        f"Key clauses:\n{clause_summary}\n\n"
        f"Generate a single, comprehensive detailed summary, key takeaways, and ELI5. Respond with JSON only."
    )
    messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_msg)]

    result = llm_router.invoke(messages, task_type="summarization", max_tokens=850, temperature=0.2)
    content = result.get("content", "")

    try:
        content = re.sub(r"^```json?\s*", "", content.strip())
        content = re.sub(r"\s*```$", "", content)
        summary = json.loads(content)
        if isinstance(summary, dict):
            detailed = summary.get("detailed_summary") or summary.get("summary") or content
            takeaways = summary.get("key_takeaways") or []
            eli5_text = summary.get("eli5") or ""

            return {
                "detailed_summary": detailed,
                "key_takeaways": takeaways,
                "eli5": eli5_text,
                # Aliases for backward compatibility
                "executive_summary": detailed[:250] + "..." if len(detailed) > 250 else detailed,
                "one_minute_summary": detailed[:150] + "..." if len(detailed) > 150 else detailed,
                "model_used": result.get("model"),
                "cached": result.get("cached", False)
            }
    except Exception:
        pass

    # Fallback parsing
    return {
        "detailed_summary": content if content else "[Detailed summary generation failed]",
        "key_takeaways": [],
        "eli5": "",
        "executive_summary": content[:250] if content else "[Summary generation failed]",
        "one_minute_summary": "",
        "model_used": result.get("model"),
        "cached": False,
        "generation_status": "partial" if content else "failed"
    }

