from typing import TypedDict, List, Dict, Any, Optional

class PipelineState(TypedDict):
    document_id: str
    user_id: int
    file_bytes: bytes
    filename: str
    ocr_result: Optional[Dict[str, Any]]
    doc_intelligence: Optional[Dict[str, Any]]
    document_type: Optional[str]
    classification_confidence: float
    clauses: List[Dict[str, Any]]
    entities: List[Dict[str, Any]]
    rule_flags: List[Dict[str, Any]]
    clause_explanations: List[Dict[str, Any]]
    summary: Optional[Dict[str, Any]]
    risk_score: int
    human_review_queue: List[Dict[str, Any]]
    llm_usage: Dict[str, Any]
    status: str
    error: Optional[str]