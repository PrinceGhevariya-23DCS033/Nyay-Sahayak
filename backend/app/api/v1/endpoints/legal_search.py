"""
Module 2 — API: POST /api/v1/legal/search & POST /api/v1/legal/judgments/search
"""
from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.models.user import User
from app.ai.legal_search.act_search import act_search
from app.ai.legal_search.judgment_search import judgment_search
from app.ai.legal_search.constitution_search import constitution_search
from app.security.rate_abuse_detector import rate_abuse_detector

router = APIRouter()


# ---------- Search Acts ----------

class LegalSearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=500)
    state: Optional[str] = None
    court: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    include_judgments: bool = True
    include_constitution: bool = True


class LegalSearchResponse(BaseModel):
    query: str
    acts: List[dict] = []
    judgments: List[dict] = []
    constitutional_refs: List[dict] = []
    total: int = 0


@router.post("/search", response_model=LegalSearchResponse)
def legal_search(
    body: LegalSearchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Search Indian Acts, Sections, Rules, Judgments, and Constitutional provisions.
    """
    ip = request.client.host if request.client else None
    allowed, reason = rate_abuse_detector.check_rate_limit(
        "search", user_id=current_user.id, ip=ip
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=reason)

    try:
        acts_results = act_search.search(body.query, state=body.state, db=db)
        judgments_results = []
        const_results = []

        if body.include_judgments:
            judgments_results = judgment_search.search(
                body.query,
                court=body.court,
                state=body.state,
                date_from=body.date_from,
                date_to=body.date_to,
                db=db,
            )

        if body.include_constitution:
            const_results = constitution_search.search(body.query, body.query, db=db)

        return {
            "query": body.query,
            "acts": acts_results,
            "judgments": judgments_results,
            "constitutional_refs": const_results,
            "total": len(acts_results) + len(judgments_results) + len(const_results),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Legal search failed: {str(exc)}"
        )


# ---------- Judgment Search ----------

class JudgmentSearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=500)
    court: Optional[str] = None
    act: Optional[str] = None
    section: Optional[str] = None
    state: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    limit: int = Field(10, ge=1, le=20)


@router.post("/judgments/search")
def search_judgments(
    body: JudgmentSearchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Search Indian court judgments (SC → HC → eCourts).
    Results are ranked by authority, relevance, and recency.
    Only verified citations are returned — never fabricated.
    """
    ip = request.client.host if request.client else None
    allowed, reason = rate_abuse_detector.check_rate_limit(
        "search", user_id=current_user.id, ip=ip
    )
    if not allowed:
        raise HTTPException(status_code=429, detail=reason)

    try:
        results = judgment_search.search(
            query=body.query,
            court=body.court,
            act=body.act,
            section=body.section,
            state=body.state,
            date_from=body.date_from,
            date_to=body.date_to,
            limit=body.limit,
            db=db,
        )
        return {"query": body.query, "judgments": results, "total": len(results)}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Judgment search failed: {str(exc)}"
        )
