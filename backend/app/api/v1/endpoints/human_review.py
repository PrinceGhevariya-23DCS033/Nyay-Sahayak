from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.base import get_db
from app.models.document import Document
from app.api.v1.endpoints.auth import oauth2_scheme, decode_token

router = APIRouter()

@router.get("/")
def review_queue(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    user_id = int(payload["sub"])
    docs = db.query(Document).filter(Document.user_id == user_id).all()
    queue = []
    for d in docs:
        for item in (d.human_review_queue or []):
            item["document_id"] = d.id
            item["filename"] = d.filename
            queue.append(item)
    return queue

@router.post("/{doc_id}/review/{clause_id}")
def mark_reviewed(doc_id: int, clause_id: str, status: str, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    user_id = int(payload["sub"])
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == user_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    queue = doc.human_review_queue or []
    for item in queue:
        if item["clause_id"] == clause_id:
            item["status"] = status
    doc.human_review_queue = queue
    db.commit()
    return {"message": "Updated"}