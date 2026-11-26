from fastapi import APIRouter
from app.api.v1.endpoints import (
    auth,
    upload,
    documents,
    chat,
    report,
    human_review,
    guidance,
    legal_search,
    legal_chat,
    document_chat,
    module3,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(upload.router, prefix="/upload", tags=["upload"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(document_chat.router, prefix="/documents", tags=["document-chat"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(report.router, prefix="/report", tags=["report"])
api_router.include_router(human_review.router, prefix="/human-review", tags=["human-review"])

# Module 2 — Legal Guidance & Research
api_router.include_router(guidance.router, prefix="/guidance", tags=["guidance"])
api_router.include_router(legal_search.router, prefix="/legal", tags=["legal-search"])
api_router.include_router(legal_chat.router, prefix="/legal", tags=["legal-chat"])

# Module 3 — Legal Document Generator
api_router.include_router(module3.router, prefix="/module3", tags=["module3-document-generator"])