"""
Module 2 — Hybrid RAG
Combines BM25 keyword search + vector similarity + metadata filtering + reranking.
Used for both legal source retrieval and document retrieval.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from app.ai.models.embeddings import embedding_service
from app.ai.vectorstore import vector_manager
from app.core.config import get_settings
import uuid

settings = get_settings()
logger = logging.getLogger(__name__)


def _tokenize(text: str) -> List[str]:
    return re.findall(r"\b\w+\b", text.lower())


def _bm25_score(query_tokens: List[str], doc_tokens: List[str], k1: float = 1.5, b: float = 0.75) -> float:
    """Simplified BM25 scoring."""
    if not query_tokens or not doc_tokens:
        return 0.0
    avg_dl = 100  # approximate average doc length
    dl = len(doc_tokens)
    score = 0.0
    tf_map = {}
    for t in doc_tokens:
        tf_map[t] = tf_map.get(t, 0) + 1

    for q_term in query_tokens:
        tf = tf_map.get(q_term, 0)
        if tf == 0:
            continue
        idf = 1.0  # simplified — full IDF requires corpus stats
        tf_norm = (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / avg_dl))
        score += idf * tf_norm
    return score


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = sum(x * x for x in a) ** 0.5
    mag_b = sum(x * x for x in b) ** 0.5
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def _metadata_filter_score(doc: Dict, filters: Dict) -> float:
    """Score boost for metadata matches (authority, jurisdiction, court)."""
    score = 0.0
    if filters.get("jurisdiction"):
        if (doc.get("jurisdiction") or "").lower() == filters["jurisdiction"].lower():
            score += 0.2
    if filters.get("state"):
        if (doc.get("state") or "").lower() == filters["state"].lower():
            score += 0.15
    if filters.get("court"):
        if filters["court"].lower() in (doc.get("court") or "").lower():
            score += 0.2
    auth = doc.get("authority_level", "")
    if auth == "primary":
        score += 0.15
    elif auth == "licensed":
        score += 0.05
    return score


class HybridRAG:
    """
    Hybrid retrieval combining BM25 + vector similarity + metadata boost + reranking.
    Used to rerank any list of retrieved legal/document items.
    """

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
        alpha: float = 0.6,   # weight for vector vs BM25 (alpha=vector, 1-alpha=BM25)
        request_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Alpha controls vector vs BM25 balance.
        0.0 = pure BM25, 1.0 = pure vector. Default 0.6 = vector-heavy.
        """
        if not candidates:
            return []

        filters = filters or {}
        req_id = request_id or str(uuid.uuid4())

        client = vector_manager.client
        kb_store = vector_manager.get_kb_store()
        
        # Embed query once
        query_vec = embedding_service.embed_single(query)

        scored = []
        doc_texts = []
        doc_metas = []
        doc_ids = []

        for i, doc in enumerate(candidates):
            doc_text = " ".join([
                str(doc.get("act_name", "")),
                str(doc.get("text", doc.get("content", ""))),
                str(doc.get("case_name", "")),
                str(doc.get("legal_issue", "")),
                str(doc.get("why_relevant", "")),
                str(doc.get("title", "")),
            ])
            doc_texts.append(doc_text)
            doc_metas.append({"request_id": req_id, "original_index": i})
            doc_ids.append(str(uuid.uuid4()))

        use_qdrant = False
        if client and kb_store and query_vec:
            try:
                # Add to Qdrant
                kb_store.add_texts(texts=doc_texts, metadatas=doc_metas, ids=doc_ids)
                
                logger.info("[EMBEDDING] provider=local model=BAAI/bge-m3 path=%s status=SUCCESS", embedding_service.local_path)

                # Search in Qdrant
                qdrant_results = kb_store.similarity_search_with_score(
                    query, 
                    k=len(candidates), 
                    filter={"request_id": req_id}
                )
                
                # Map Qdrant results back
                for q_doc, q_score in qdrant_results:
                    idx = q_doc.metadata.get("original_index")
                    if idx is not None:
                        doc = candidates[idx]
                        doc["_hybrid_score"] = q_score + _metadata_filter_score(doc, filters)
                        scored.append(doc)
                
                logger.info("[QDRANT] collection=%s candidates=%d selected=%d", settings.QDRANT_COLLECTION_KB, len(candidates), len(scored))
                use_qdrant = True
            except Exception as e:
                logger.warning("Qdrant ranking failed: %s", e)
        
        if not use_qdrant:
            # Fallback to local similarity if Qdrant fails
            query_tokens = _tokenize(query)
            for i, doc in enumerate(candidates):
                doc_text = doc_texts[i]
                doc_tokens = _tokenize(doc_text)

                bm25 = _bm25_score(query_tokens, doc_tokens)
                bm25_norm = min(bm25 / 10.0, 1.0)

                if query_vec:
                    doc_vec = doc.get("_embedding", [])
                    if not doc_vec and doc_text.strip():
                        doc_vec = embedding_service.embed_single(doc_text[:500])
                    vec_score = _cosine_similarity(query_vec, doc_vec) if doc_vec else 0.5
                else:
                    vec_score = 0.5

                meta_boost = _metadata_filter_score(doc, filters)
                combined = alpha * vec_score + (1 - alpha) * bm25_norm + meta_boost
                doc["_hybrid_score"] = round(combined, 4)
                scored.append(doc)

        ranked = sorted(scored, key=lambda x: x.get("_hybrid_score", 0), reverse=True)
        return ranked[:top_k]

    def filter_by_metadata(
        self,
        items: List[Dict],
        jurisdiction: Optional[str] = None,
        state: Optional[str] = None,
        authority_level: Optional[str] = None,
    ) -> List[Dict]:
        """Hard metadata filter (remove items that definitely don't match)."""
        filtered = []
        for item in items:
            if jurisdiction and item.get("jurisdiction") and \
               jurisdiction.lower() not in item["jurisdiction"].lower():
                continue
            filtered.append(item)
        return filtered


hybrid_rag = HybridRAG()
