"""
Module 2 — API: POST /api/v1/documents/{document_id}/chat
Document-grounded legal chat combining Module 1 document retrieval with Indian legal research.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.models.user import User
from app.models.document import Document
from app.ai.chat.document_chat import document_chat_engine
from app.security.rate_abuse_detector import rate_abuse_detector

router = APIRouter()


class DocumentChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=3000)
    conversation_id: Optional[int] = None
    state: Optional[str] = Field(None, description="Indian state for jurisdiction-specific law")
    language: str = Field("en", description="Response language: en | hi | gu")


class DocumentClauseRef(BaseModel):
    act: str = ""
    url: str = ""


class JudgmentRef(BaseModel):
    case_name: str = ""
    url: str = ""


class DocumentChatResponse(BaseModel):
    conversation_id: int
    answer: str
    document_clauses_used: int = 0
    legal_sources_used: int = 0
    acts: List[DocumentClauseRef] = []
    judgments: List[JudgmentRef] = []
    latency_ms: int = 0
    warning: Optional[str] = None


@router.post("/{document_id}/chat", response_model=DocumentChatResponse)
def chat_with_document(
    document_id: int,
    body: DocumentChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Chat with an uploaded legal document.
    Retrieves relevant clauses from Module 1's document store and combines
    with dynamically retrieved Indian law when the question requires it.
    """
    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id,
    ).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    if doc.status not in ("completed", "done", "processed", "ready"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Document is not ready for chat (status: {doc.status}).",
        )

    ip = request.client.host if request.client else None
    allowed, reason = rate_abuse_detector.check_rate_limit(
        "chat", user_id=current_user.id, ip=ip
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=reason)

    size_ok, size_reason = rate_abuse_detector.check_input_size(body.message)
    if not size_ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=size_reason)

    try:
        result = document_chat_engine.chat(
            message=body.message,
            document_id=document_id,
            conversation_id=body.conversation_id,
            user_id=current_user.id,
            state=body.state,
            language=body.language,
            db=db,
        )
        return result
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document chat failed: {str(exc)}",
        )
