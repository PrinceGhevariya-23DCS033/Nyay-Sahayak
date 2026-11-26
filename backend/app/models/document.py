from sqlalchemy import Column, Integer, String, Float, JSON, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.sql import func
from app.db.base import Base

class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    filename = Column(String, nullable=False)
    storage_key = Column(String, nullable=False)
    status = Column(String, default="uploaded")  # uploaded, processing, completed, failed
    processing_stage = Column(String, default="")
    document_type = Column(String)
    classification_confidence = Column(Float)
    ocr_confidence = Column(Float)
    risk_score = Column(Integer)
    summary = Column(JSON)
    red_flags = Column(JSON)
    entities = Column(JSON)
    clauses = Column(JSON)
    metadata_json = Column(JSON)
    human_review_queue = Column(JSON)
    llm_usage = Column(JSON)
    error = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
