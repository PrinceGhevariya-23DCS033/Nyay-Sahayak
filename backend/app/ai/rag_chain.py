
from typing import List, Dict, Any
from app.core.config import get_settings
from app.ai.vectorstore import vector_manager

settings = get_settings()

class RAGRetriever:
    def __init__(self):
        self._reranker = None
        self._reranker_available = None

    @property
    def reranker(self):
        if self._reranker_available is False:
            return None
        if self._reranker is None:
            try:
                from sentence_transformers import CrossEncoder
                self._reranker = CrossEncoder(settings.HF_RERANKER_MODEL, max_length=512)
                self._reranker_available = True
            except Exception:
                self._reranker = None
                self._reranker_available = False
        return self._reranker

    def retrieve_legal_refs(self, query: str, top_k: int = 5, final_k: int = 3) -> List[Dict[str, Any]]:
        store = vector_manager.get_kb_store()
        if store is None:
            return []
        try:
            docs = store.similarity_search(query, k=top_k)
        except Exception:
            return []
        if not docs:
            return []

        pairs = [[query, d.page_content] for d in docs]
        try:
            if self.reranker is not None:
                scores = self.reranker.predict(pairs)
                ranked = sorted(zip(docs, scores), key=lambda x: x[1], reverse=True)[:final_k]
            else:
                ranked = list(zip(docs, [0.0] * len(docs)))[:final_k]
        except Exception:
            ranked = list(zip(docs, [0.0] * len(docs)))[:final_k]

        return [{
            "text": d.page_content[:400],
            "source": d.metadata.get("source", "Unknown"),
            "score": float(s)
        } for d, s in ranked]

    def retrieve_doc_clauses(self, document_id: str, query: str, top_k: int = 5, final_k: int = 3) -> List[Dict[str, Any]]:
        store = vector_manager.get_doc_store()
        if store is None:
            return []
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            filt = Filter(
                must=[FieldCondition(key="metadata.document_id", match=MatchValue(value=document_id))]
            )
            docs = store.similarity_search(query, k=top_k, filter=filt)
        except Exception:
            return []
        if not docs:
            return []

        pairs = [[query, d.page_content] for d in docs]
        try:
            if self.reranker is not None:
                scores = self.reranker.predict(pairs)
                ranked = sorted(zip(docs, scores), key=lambda x: x[1], reverse=True)[:final_k]
            else:
                ranked = list(zip(docs, [0.0] * len(docs)))[:final_k]
        except Exception:
            ranked = list(zip(docs, [0.0] * len(docs)))[:final_k]

        return [{
            "text": d.page_content[:400],
            "clause_id": d.metadata.get("clause_id", ""),
            "page_number": d.metadata.get("page_number", 0),
            "heading": d.metadata.get("heading", ""),
            "score": float(s)
        } for d, s in ranked]

rag_retriever = RAGRetriever()
