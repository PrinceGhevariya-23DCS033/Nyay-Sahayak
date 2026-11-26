"""
Module 2 — Database Models
Legal Sources, Searches, Results, Cache, Conversations
"""
from sqlalchemy import (
    Column, Integer, String, Float, JSON, DateTime, ForeignKey,
    Text, Boolean, Enum as SAEnum
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.db.base import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class SourceAuthorityTier(str, enum.Enum):
    """Authority tier of a legal source (distinct from security TrustTier)."""
    PRIMARY = "primary"          # official/statutory
    LICENSED = "licensed"        # authorized/licensed data provider
    SECONDARY = "secondary"      # supplementary / discovery only


class LegalVersionStatus(str, enum.Enum):
    ACTIVE = "active"
    AMENDED = "amended"
    REPEALED = "repealed"
    REPLACED = "replaced"
    NOT_YET_EFFECTIVE = "not_yet_effective"
    UNKNOWN = "unknown"


class MessageRole(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


# ---------------------------------------------------------------------------
# Legal Source — master registry of providers / documents retrieved
# ---------------------------------------------------------------------------

class LegalSource(Base):
    __tablename__ = "legal_sources"

    id = Column(Integer, primary_key=True, index=True)
    source_name = Column(String(255), nullable=False)          # e.g. "India Code"
    source_type = Column(String(100), nullable=False)          # ACT, SECTION, JUDGMENT …
    authority_level = Column(
        SAEnum(SourceAuthorityTier, name="source_authority_tier"),
        default=SourceAuthorityTier.PRIMARY,
    )
    url = Column(Text)
    jurisdiction = Column(String(100), default="India")
    retrieved_at = Column(DateTime(timezone=True), server_default=func.now())
    last_updated = Column(DateTime(timezone=True))
    publication_date = Column(DateTime(timezone=True))
    content_hash = Column(String(64))                          # SHA-256 hex

    # Relationships
    results = relationship("LegalResult", back_populates="source")

    def to_dict(self):
        return {
            "source_id": self.id,
            "source_name": self.source_name,
            "source_type": self.source_type,
            "authority_level": self.authority_level,
            "url": self.url,
            "jurisdiction": self.jurisdiction,
            "retrieved_at": str(self.retrieved_at) if self.retrieved_at else None,
        }


# ---------------------------------------------------------------------------
# Legal Search — a user search session
# ---------------------------------------------------------------------------

class LegalSearch(Base):
    __tablename__ = "legal_searches"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    query = Column(Text, nullable=False)
    jurisdiction = Column(String(100), default="India")
    state = Column(String(100))
    language = Column(String(20), default="en")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    results = relationship("LegalResult", back_populates="search")


# ---------------------------------------------------------------------------
# Legal Result — individual result item from a search
# ---------------------------------------------------------------------------

class LegalResult(Base):
    __tablename__ = "legal_results"

    id = Column(Integer, primary_key=True, index=True)
    search_id = Column(Integer, ForeignKey("legal_searches.id"), nullable=True)
    source_id = Column(Integer, ForeignKey("legal_sources.id"), nullable=True)
    result_type = Column(String(100))                          # ACT, SECTION, JUDGMENT …
    title = Column(Text)
    citation = Column(Text)
    url = Column(Text)
    relevance_score = Column(Float, default=0.0)
    metadata_json = Column(JSON)                               # arbitrary metadata
    version_status = Column(
        SAEnum(LegalVersionStatus, name="legal_version_status"),
        default=LegalVersionStatus.UNKNOWN,
    )

    # Relationships
    search = relationship("LegalSearch", back_populates="results")
    source = relationship("LegalSource", back_populates="results")


# ---------------------------------------------------------------------------
# Legal Cache — time-boxed cache of retrieved legal content
# ---------------------------------------------------------------------------

class LegalCache(Base):
    __tablename__ = "legal_cache"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(100), nullable=False)             # e.g. "india_code"
    cache_key = Column(String(512), nullable=False, index=True, unique=True)
    content = Column(JSON, nullable=False)
    version_date = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# Conversation — a chat session, optionally tied to a document
# ---------------------------------------------------------------------------

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    title = Column(String(500))
    state = Column(String(100))                               # Indian state context
    language = Column(String(20), default="en")
    retrieved_sources = Column(JSON)                          # summary of last retrieved sources
    legal_context = Column(JSON)                              # running legal context
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    messages = relationship(
        "ConversationMessage", back_populates="conversation",
        order_by="ConversationMessage.created_at"
    )


# ---------------------------------------------------------------------------
# Conversation Message — individual turn within a conversation
# ---------------------------------------------------------------------------

class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    role = Column(SAEnum(MessageRole, name="message_role"), nullable=False)
    content = Column(Text, nullable=False)
    sources_used = Column(JSON)                               # citations used in this turn
    confidence = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")
