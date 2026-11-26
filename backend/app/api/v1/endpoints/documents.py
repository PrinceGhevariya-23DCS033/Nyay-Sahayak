from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.models.document import Document
from app.api.v1.endpoints.auth import oauth2_scheme, decode_token
from typing import List

router = APIRouter()

@router.get("/")
def list_documents(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    user_id = int(payload["sub"])
    docs = db.query(Document).filter(Document.user_id == user_id).order_by(Document.created_at.desc()).all()
    return [{"id": d.id, "filename": d.filename, "status": d.status, "document_type": d.document_type, "risk_score": d.risk_score, "created_at": d.created_at} for d in docs]

@router.get("/{doc_id}")
def get_document(doc_id: int, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    user_id = int(payload["sub"])
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == user_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": doc.id,
        "filename": doc.filename,
        "status": doc.status,
        "processing_stage": doc.processing_stage,
        "document_type": doc.document_type,
        "classification_confidence": doc.classification_confidence,
        "ocr_confidence": doc.ocr_confidence,
        "risk_score": doc.risk_score,
        "summary": doc.summary,
        "red_flags": doc.red_flags,
        "entities": doc.entities,
        "clauses": doc.clauses,
        "metadata_json": doc.metadata_json,
        "human_review_queue": doc.human_review_queue,
        "llm_usage": doc.llm_usage,
        "created_at": doc.created_at
    }