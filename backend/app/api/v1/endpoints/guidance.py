"""
Module 2 — API: POST /api/v1/guidance/analyze
Legal situation analysis endpoint.
"""
from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.models.user import User
from app.ai.guidance_engine import guidance_engine
from app.security.rate_abuse_detector import rate_abuse_detector

router = APIRouter()


class GuidanceRequest(BaseModel):
    situation: str = Field(..., min_length=10, max_length=5000,
                           description="Describe your legal situation in your own words")
    state: Optional[str] = Field(None, description="Indian state (e.g. Gujarat, Maharashtra)")
    language: str = Field("en", description="Response language: en | hi | gu")
    document_id: Optional[int] = Field(None, description="Module 1 document ID for document-grounded analysis")


class LegalIssue(BaseModel):
    issue: str
    confidence: float


class RelevantLaw(BaseModel):
    act: str
    section: str
    relevance: str
    source: str
    url: str
    status: str = "unknown"


class Judgment(BaseModel):
    case_name: str
    court: str
    date: str
    citation: str
    why_relevant: str
    source_url: str
    relevance_score: float


class ActionStep(BaseModel):
    step: int
    action: str
    reason: str
    source_ids: List[str] = []


class Source(BaseModel):
    source_name: str
    source_type: str
    url: str
    authority_level: str = "primary"
    jurisdiction: str = "India"


class GuidanceResponse(BaseModel):
    request_id: str
    summary: str
    legal_issues: List[LegalIssue] = []
    relevant_laws: List[RelevantLaw] = []
    constitutional_references: List[dict] = []
    judgments: List[Judgment] = []
    action_plan: List[ActionStep] = []
    questions_to_clarify: List[str] = []
    limitations: List[str] = []
    confidence: float
    sources: List[Source] = []
    latency_ms: int = 0


@router.post("/analyze", response_model=GuidanceResponse)
def analyze_situation(
    body: GuidanceRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Analyze a legal situation using the full Indian legal research pipeline.
    Returns relevant laws, judgments, and a step-by-step informational plan.
    """
    ip = request.client.host if request.client else None
    allowed, reason = rate_abuse_detector.check_rate_limit(
        "guidance", user_id=current_user.id, ip=ip
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=reason)

    try:
        result = guidance_engine.analyze(
            situation=body.situation,
            state=body.state,
            language=body.language,
            document_id=body.document_id,
            user_id=current_user.id,
            db=db,
        )
        return result
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Legal analysis failed: {str(exc)}"
        )
