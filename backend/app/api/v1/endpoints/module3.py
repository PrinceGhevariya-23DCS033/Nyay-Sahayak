"""
Module 3 — API Endpoints
  POST /api/v1/module3/notice        — Generate Legal Notice
  POST /api/v1/module3/complaint     — Generate Complaint
  POST /api/v1/module3/reply         — Generate Reply
  POST /api/v1/module3/export/docx   — Export document as DOCX
  POST /api/v1/module3/export/pdf    — Export document as PDF
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.models.user import User
from app.module3.document_generator import (
    generate_legal_notice,
    generate_complaint,
    generate_reply,
    SUCCESS,
)
from app.module3.export_service import export_docx, export_pdf

import io
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class UserFacts(BaseModel):
    """Optional additional structured facts provided by the user."""
    sender_name: Optional[str] = None
    sender_address: Optional[str] = None
    recipient_name: Optional[str] = None
    recipient_address: Optional[str] = None
    amount: Optional[str] = None
    date_of_incident: Optional[str] = None
    order_number: Optional[str] = None
    payment_method: Optional[str] = None
    evidence_available: Optional[str] = None
    requested_remedy: Optional[str] = None
    previous_communications: Optional[str] = None
    other: Optional[str] = None


class NoticeRequest(BaseModel):
    situation: str = Field(..., min_length=20, max_length=8000,
                           description="Describe your dispute situation")
    user_facts: Optional[UserFacts] = Field(None, description="Optional structured facts")
    state: Optional[str] = Field(None, description="Indian state for jurisdiction context")


class ComplaintRequest(BaseModel):
    situation: str = Field(..., min_length=20, max_length=8000,
                           description="Describe your grievance")
    user_facts: Optional[UserFacts] = Field(None, description="Optional structured facts")
    state: Optional[str] = Field(None, description="Indian state for jurisdiction context")


class ReplyRequest(BaseModel):
    situation: str = Field(..., min_length=20, max_length=8000,
                           description="Describe your position and the dispute you are replying to")
    received_document_text: Optional[str] = Field(
        None, max_length=10000,
        description="Text of the received notice/complaint (paste or extracted)"
    )
    received_document_id: Optional[int] = Field(
        None, description="Module 1 document ID (if uploaded)"
    )
    user_facts: Optional[UserFacts] = Field(None, description="Optional structured facts")
    state: Optional[str] = Field(None, description="Indian state for jurisdiction context")


class VerifiedLaw(BaseModel):
    act: str
    section: str
    relevance: str
    source: str = ""
    url: str = ""
    status: str = "current"


class VerifiedJudgment(BaseModel):
    case_name: str
    court: str
    date: str
    citation: str = ""
    why_relevant: str
    source_url: str = ""
    relevance_score: float = 0.0


class LegalSource(BaseModel):
    source_name: str
    source_type: str
    url: str
    authority_level: str = "primary"
    jurisdiction: str = "India"


class DocumentResponse(BaseModel):
    request_id: str
    document_type: str
    document_text: str
    research_status: str
    status: str
    acts: List[Dict[str, Any]] = []
    judgments: List[Dict[str, Any]] = []
    sources: List[Dict[str, Any]] = []
    questions_to_clarify: List[str] = []
    provider: str = ""
    model: str = ""
    latency_ms: int = 0


class ExportRequest(BaseModel):
    document_text: str = Field(..., min_length=10)
    title: str = Field("Legal Document", max_length=120)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/notice", response_model=DocumentResponse)
def create_legal_notice(
    body: NoticeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generate a professional Legal Notice.
    Runs Module 2 legal research → LLM document generation.
    """
    logger.info(
        "[MODULE3] POST /module3/notice user_id=%s situation_len=%d",
        current_user.id, len(body.situation)
    )
    try:
        result = generate_legal_notice(
            situation=body.situation,
            user_facts=body.user_facts.model_dump(exclude_none=True) if body.user_facts else None,
            state=body.state,
            user_id=current_user.id,
            db=db,
        )
        return result
    except Exception as exc:
        logger.error("[MODULE3] notice generation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Legal notice generation failed: {str(exc)}",
        )


@router.post("/complaint", response_model=DocumentResponse)
def create_complaint(
    body: ComplaintRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generate a formal Complaint.
    Runs Module 2 legal research → determines appropriate forum → LLM generation.
    """
    logger.info(
        "[MODULE3] POST /module3/complaint user_id=%s situation_len=%d",
        current_user.id, len(body.situation)
    )
    try:
        result = generate_complaint(
            situation=body.situation,
            user_facts=body.user_facts.model_dump(exclude_none=True) if body.user_facts else None,
            state=body.state,
            user_id=current_user.id,
            db=db,
        )
        return result
    except Exception as exc:
        logger.error("[MODULE3] complaint generation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Complaint generation failed: {str(exc)}",
        )


@router.post("/reply", response_model=DocumentResponse)
def create_reply(
    body: ReplyRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generate a Reply to a received legal notice / complaint.
    Reuses Module 1 document analysis (if document_id provided) + Module 2 research.
    """
    logger.info(
        "[MODULE3] POST /module3/reply user_id=%s situation_len=%d",
        current_user.id, len(body.situation)
    )

    # Load Module 1 document analysis if document_id provided
    received_doc_analysis = None
    if body.received_document_id:
        try:
            from app.models.document import Document
            doc = db.query(Document).filter(
                Document.id == body.received_document_id,
                Document.user_id == current_user.id,
            ).first()
            if doc:
                received_doc_analysis = {
                    "document_type": doc.document_type or "Unknown",
                    "summary": doc.summary or "",
                    "red_flags": doc.red_flags or "",
                    "entities": str(doc.entities or ""),
                    "clauses": str(doc.clauses or ""),
                }
                logger.info(
                    "[MODULE1] document_analysis=loaded doc_id=%s doc_type=%s",
                    doc.id, doc.document_type
                )
        except Exception as exc:
            logger.warning("[MODULE1] Failed to load document analysis: %s", exc)

    try:
        result = generate_reply(
            situation=body.situation,
            received_document_text=body.received_document_text,
            received_document_analysis=received_doc_analysis,
            user_facts=body.user_facts.model_dump(exclude_none=True) if body.user_facts else None,
            state=body.state,
            user_id=current_user.id,
            db=db,
        )
        return result
    except Exception as exc:
        logger.error("[MODULE3] reply generation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Reply generation failed: {str(exc)}",
        )


@router.post("/export/docx")
def download_docx(
    body: ExportRequest,
    current_user: User = Depends(get_current_user),
):
    """Export the legal document as a DOCX file."""
    try:
        docx_bytes = export_docx(body.document_text, title=body.title)
        return StreamingResponse(
            io.BytesIO(docx_bytes),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{_safe_filename(body.title)}.docx"'},
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        logger.error("[MODULE3] DOCX export failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"DOCX export failed: {str(exc)}",
        )


@router.post("/export/pdf")
def download_pdf(
    body: ExportRequest,
    current_user: User = Depends(get_current_user),
):
    """Export the legal document as a PDF file."""
    try:
        pdf_bytes = export_pdf(body.document_text, title=body.title)
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{_safe_filename(body.title)}.pdf"'},
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        logger.error("[MODULE3] PDF export failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"PDF export failed: {str(exc)}",
        )


def _safe_filename(title: str) -> str:
    import re
    return re.sub(r"[^\w\-_]", "_", title)[:60]
