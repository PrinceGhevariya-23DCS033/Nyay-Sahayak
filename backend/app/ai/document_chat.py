
from typing import Dict, Any
from langchain_core.messages import SystemMessage, HumanMessage
from app.ai.llm_router import llm_router
from app.ai.rag_chain import rag_retriever
import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = "You are a legal document assistant. Answer the user's question using ONLY the provided document clauses and legal references. Cite the clause ID and page number for every claim. If unsure, say so. Do not hallucinate."

def chat_with_document(document_id: str, question: str, history: list) -> Dict[str, Any]:
    # Fast path: try RAG but don't block if vector store is down
    clauses = []
    legal_refs = []
    try:
        clauses = rag_retriever.retrieve_doc_clauses(document_id, question, top_k=5, final_k=3)
    except Exception as e:
        logger.warning(f"Doc clause RAG failed, continuing without: {e}")

    try:
        legal_refs = rag_retriever.retrieve_legal_refs(question, top_k=3, final_k=2)
    except Exception as e:
        logger.warning(f"Legal ref RAG failed, continuing without: {e}")

    parts = ["Document clauses:"]
    for c in clauses:
        parts.append("- " + c["clause_id"] + " (Page " + str(c["page_number"]) + "): " + c["text"])
    parts.append("Legal references:")
    for r in legal_refs:
        parts.append("- " + r["text"] + " (Source: " + r["source"] + ")")

    context = "\n".join(parts)
    user_msg = context + "\n\nQuestion: " + question + "\nProvide a concise answer with citations."
    messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_msg)]

    result = llm_router.invoke(messages, task_type="document_chat", max_tokens=600, temperature=0.1)
    return {
        "answer": result.get("content", ""),
        "citations": clauses,
        "legal_refs": legal_refs,
        "model_used": result.get("model"),
        "cached": result.get("cached", False)
    }
