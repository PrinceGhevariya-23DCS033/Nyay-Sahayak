from typing import Dict, Any
from datetime import datetime

def generate_report_data(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "generated_at": datetime.utcnow().isoformat(),
        "document_type": doc.get("document_type"),
        "risk_score": doc.get("risk_score"),
        "classification_confidence": doc.get("classification_confidence"),
        "ocr_confidence": doc.get("ocr_confidence"),
        "summary": doc.get("summary"),
        "red_flags": doc.get("red_flags"),
        "entities": doc.get("entities"),
        "clauses": doc.get("clauses"),
        "human_review_queue": doc.get("human_review_queue"),
        "llm_usage": doc.get("llm_usage")
    }