"""
Module 2 — API: POST /api/v1/legal/chat
General legal guidance chat endpoint.
"""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.models.user import User
from app.ai.chat.legal_chat import legal_chat_engine
from app.security.rate_abuse_detector import rate_abuse_detector

router = APIRouter()


class LegalChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=3000)
    conversation_id: Optional[int] = None
    state: Optional[str] = None
    language: str = Field("en", description="en | hi | gu")


@router.post("/chat")
def legal_chat(
    body: LegalChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Conversational Indian legal guidance.
    Supports follow-up questions, multilingual responses (en/hi/gu),
    and dynamic retrieval of current Indian law.
    """
    ip = request.client.host if request.client else None
    allowed, reason = rate_abuse_detector.check_rate_limit(
        "chat", user_id=current_user.id, ip=ip
    )
    if not allowed:
        raise HTTPException(status_code=429, detail=reason)

    try:
        result = legal_chat_engine.chat(
            message=body.message,
            conversation_id=body.conversation_id,
            user_id=current_user.id,
            state=body.state,
            language=body.language,
            db=db,
        )
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Legal chat failed: {str(exc)}")
