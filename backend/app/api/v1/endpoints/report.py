from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.models.document import Document
from app.report.generator import generate_report_data
from app.api.v1.endpoints.auth import oauth2_scheme, decode_token

router = APIRouter()

@router.get("/{doc_id}")
def get_report(doc_id: int, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    user_id = int(payload["sub"])
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == user_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    report = generate_report_data({
        "document_type": doc.document_type,
        "risk_score": doc.risk_score,
        "classification_confidence": doc.classification_confidence,
        "ocr_confidence": doc.ocr_confidence,
        "summary": doc.summary,
        "red_flags": doc.red_flags,
        "entities": doc.entities,
        "clauses": doc.clauses,
        "human_review_queue": doc.human_review_queue,
        "llm_usage": doc.llm_usage
    })
    return report