"""
Module 2 — Document RAG
Layer 2: Retrieves relevant clauses from Module 1's uploaded documents.
Reuses Module 1's Qdrant vector store — NO duplication of OCR/PDF parsing.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.ai.models.embeddings import embedding_service

settings = get_settings()
logger = logging.getLogger(__name__)

try:
    from qdrant_client import QdrantClient
    from qdrant_client.models import Filter, FieldCondition, MatchValue
    _QDRANT_AVAILABLE = True
except ImportError:
    _QDRANT_AVAILABLE = False
    QdrantClient = None


class DocumentRAG:
    """
    Retrieves relevant clauses from Module 1's Qdrant document store.
    Uses Module 1's existing 'doc_clauses' collection.
    """

    def __init__(self):
        self._client: Optional[object] = None
        if _QDRANT_AVAILABLE:
            try:
                self._client = QdrantClient(url=settings.QDRANT_URL, timeout=10)
                logger.info("DocumentRAG: Qdrant client connected at %s", settings.QDRANT_URL)
            except Exception as exc:
                logger.warning("DocumentRAG: Qdrant unavailable — %s", exc)

    def retrieve(
        self,
        query: str,
        document_id: int,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve top_k relevant clauses from the specified document.
        Uses Module 1's 'doc_clauses' Qdrant collection.
        """
        if not self._client:
            logger.warning("DocumentRAG: Qdrant not available.")
            return []

        query_vec = embedding_service.embed_single(query)
        if not query_vec:
            logger.warning("DocumentRAG: embedding failed for query.")
            return []

        try:
            results = self._client.search(
                collection_name=settings.QDRANT_COLLECTION_DOCS,
                query_vector=query_vec,
                query_filter=Filter(
                    must=[FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )]
                ),
                limit=top_k,
                with_payload=True,
                with_vectors=False,
            )
        except Exception as exc:
            logger.warning("DocumentRAG: Qdrant search failed — %s", exc)
            return []

        clauses = []
        for hit in results:
            payload = hit.payload or {}
            clauses.append({
                "document_id": document_id,
                "clause_id": payload.get("clause_id", ""),
                "page": payload.get("page_number", payload.get("page", "")),
                "text": payload.get("text", payload.get("content", "")),
                "score": hit.score,
                "metadata": {
                    k: v for k, v in payload.items()
                    if k not in ("text", "content", "embedding")
                },
            })

        logger.info(
            "DocumentRAG: document_id=%d query='%s' → %d clauses",
            document_id, query[:60], len(clauses)
        )
        return clauses

    def retrieve_by_clause(
        self,
        document_id: int,
        clause_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve a specific clause by ID."""
        if not self._client:
            return None
        try:
            results = self._client.scroll(
                collection_name=settings.QDRANT_COLLECTION_DOCS,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                        FieldCondition(key="clause_id", match=MatchValue(value=clause_id)),
                    ]
                ),
                limit=1,
                with_payload=True,
            )
            points, _ = results
            if points:
                p = points[0]
                return {
                    "document_id": document_id,
                    "clause_id": clause_id,
                    "text": p.payload.get("text", ""),
                    "page": p.payload.get("page_number", ""),
                }
        except Exception as exc:
            logger.warning("DocumentRAG.retrieve_by_clause failed: %s", exc)
        return None


document_rag = DocumentRAG()
